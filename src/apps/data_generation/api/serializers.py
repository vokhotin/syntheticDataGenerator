from pathlib import Path

from rest_framework import serializers

ALLOWED_EXTENSIONS = {".sql", ".txt", ".ddl"}


class UploadFileSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, value):
        ext = Path(value.name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise serializers.ValidationError(
                f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )
        content = value.read()
        value.seek(0)
        if not content.strip():
            raise serializers.ValidationError("File must not be empty.")
        return value


class ApplySerializer(serializers.Serializer):
    generatedId = serializers.UUIDField()  # noqa: N815
    fileId = serializers.UUIDField()  # noqa: N815
    rowsPerTable = serializers.IntegerField(min_value=1, max_value=1000)  # noqa: N815


class ModifySerializer(serializers.Serializer):
    generatedId = serializers.UUIDField()  # noqa: N815
    prompt = serializers.CharField(min_length=1)


class HistoryMessageSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=["user", "assistant"])
    content = serializers.CharField(min_length=1)


class ChatSerializer(serializers.Serializer):
    generatedId = serializers.UUIDField()  # noqa: N815
    message = serializers.CharField(min_length=1)
    history = HistoryMessageSerializer(many=True, default=list)
