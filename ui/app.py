from __future__ import annotations

import json
import os
from collections.abc import Generator

import requests
import streamlit as st

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1/generate-synthetic-data")


def _parse_sse(response: requests.Response) -> Generator[dict]:
    for line in response.iter_lines():
        if not line:
            continue
        text = line.decode("utf-8") if isinstance(line, bytes) else line
        if text.startswith("data: "):
            yield json.loads(text[6:])


def _stream_chat_text(generated_id: str, message: str, history: list[dict]) -> Generator[str]:
    with requests.post(
        f"{API_BASE}/chat",
        json={"generatedId": generated_id, "message": message, "history": history},
        stream=True,
        timeout=120,
    ) as r:
        for payload in _parse_sse(r):
            if payload.get("event") == "chunk":
                yield payload.get("text", "")
            elif payload.get("event") in ("done", "error"):
                break


# ── page setup ─────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Synthetic Data Generator", layout="wide")
st.title("Synthetic Data Generator")

for key, default in [
    ("file_id", None),
    ("generated_id", None),
    ("preview_rows", {}),
    ("chat_history", []),
]:
    if key not in st.session_state:
        st.session_state[key] = default

tab_upload, tab_generate, tab_modify, tab_apply, tab_chat = st.tabs(
    ["📁 Upload", "⚡ Generate", "✏️ Modify", "✅ Apply", "💬 Chat"]
)

# ── Upload ─────────────────────────────────────────────────────────────────────
with tab_upload:
    st.subheader("Upload a DDL schema file")
    uploaded = st.file_uploader("Choose a file", type=["sql", "ddl", "txt"])
    if uploaded and st.button("Upload"):
        with st.spinner("Uploading…"):
            resp = requests.post(
                f"{API_BASE}/upload",
                files={"file": (uploaded.name, uploaded.getvalue(), "text/plain")},
                timeout=30,
            )
        if resp.status_code == 201:
            st.session_state.file_id = resp.json()["id"]
            st.success(f"Uploaded — file ID: `{st.session_state.file_id}`")
        else:
            st.error(f"Upload failed ({resp.status_code}): {resp.text}")

    if st.session_state.file_id:
        st.info(f"Active file ID: `{st.session_state.file_id}`")

# ── Generate ───────────────────────────────────────────────────────────────────
with tab_generate:
    st.subheader("Generate preview rows (3 per table)")
    if not st.session_state.file_id:
        st.warning("Upload a DDL file first.")
    else:
        temperature = st.slider("Temperature (0–100)", 0, 100, 70)
        if st.button("Generate"):
            rows: dict[str, list] = {}
            error_msg: str | None = None
            with st.spinner("Streaming preview from Gemini…"):
                with requests.get(
                    f"{API_BASE}/generate",
                    params={"fileId": st.session_state.file_id, "temperature": temperature},
                    stream=True,
                    timeout=120,
                ) as r:
                    for payload in _parse_sse(r):
                        event = payload.get("event")
                        if event == "start":
                            st.session_state.generated_id = payload["generatedId"]
                        elif event == "row":
                            rows.setdefault(payload["table"], []).append(payload["row"])
                        elif event == "error":
                            error_msg = payload.get("message")
                            break
            if error_msg:
                st.error(f"Generation error: {error_msg}")
            else:
                st.session_state.preview_rows = rows

        if st.session_state.preview_rows:
            st.success(f"Generated ID: `{st.session_state.generated_id}`")
            for table, table_rows in st.session_state.preview_rows.items():
                st.subheader(f"Table: {table}")
                st.dataframe(table_rows, use_container_width=True)

# ── Modify ─────────────────────────────────────────────────────────────────────
with tab_modify:
    st.subheader("Refine preview with a prompt")
    if not st.session_state.generated_id:
        st.warning("Generate a preview first.")
    else:
        prompt = st.text_area(
            "Modification prompt",
            placeholder="e.g. Make all first names Russian names.",
        )
        if st.button("Modify") and prompt:
            rows = {}
            error_msg = None
            with st.spinner("Applying modifications…"):
                with requests.post(
                    f"{API_BASE}/modify",
                    json={"generatedId": st.session_state.generated_id, "prompt": prompt},
                    stream=True,
                    timeout=120,
                ) as r:
                    for payload in _parse_sse(r):
                        event = payload.get("event")
                        if event == "row":
                            rows.setdefault(payload["table"], []).append(payload["row"])
                        elif event == "done":
                            break
                        elif event == "error":
                            error_msg = payload.get("message")
                            break
            if error_msg:
                st.error(f"Modify error: {error_msg}")
            elif rows:
                st.session_state.preview_rows = rows
                st.success("Preview updated.")

        if st.session_state.preview_rows:
            for table, table_rows in st.session_state.preview_rows.items():
                st.subheader(f"Table: {table}")
                st.dataframe(table_rows, use_container_width=True)

# ── Apply ──────────────────────────────────────────────────────────────────────
with tab_apply:
    st.subheader("Apply full dataset to the database")
    if not st.session_state.generated_id:
        st.warning("Generate a preview first.")
    else:
        rows_per_table = st.number_input("Rows per table", min_value=1, max_value=1000, value=100)
        if st.button("Apply"):
            with st.spinner("Generating and applying data…"):
                resp = requests.post(
                    f"{API_BASE}/apply",
                    json={
                        "generatedId": st.session_state.generated_id,
                        "fileId": st.session_state.file_id,
                        "rowsPerTable": int(rows_per_table),
                    },
                    timeout=300,
                )
            if resp.status_code == 200:
                st.success("Dataset applied to the database!")
            else:
                st.error(f"Apply failed ({resp.status_code}): {resp.text}")

# ── Chat ───────────────────────────────────────────────────────────────────────
with tab_chat:
    st.subheader("Chat with your dataset")
    if not st.session_state.generated_id:
        st.warning("Generate a preview first.")
    else:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.write(msg["content"])

        user_input = st.chat_input("Ask something about the data…")
        if user_input:
            st.session_state.chat_history.append({"role": "user", "content": user_input})
            with st.chat_message("user"):
                st.write(user_input)

            history_for_api = st.session_state.chat_history[:-1]
            with st.chat_message("assistant"):
                full_response = st.write_stream(
                    _stream_chat_text(
                        st.session_state.generated_id,
                        user_input,
                        history_for_api,
                    )
                )
            st.session_state.chat_history.append({"role": "assistant", "content": full_response})
