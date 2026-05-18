from split_settings.tools import include

include(
    "conf/app.py",
    "conf/cors.py",
    "conf/db.py",
    "conf/installed_apps.py",
    "conf/middleware.py",
    "conf/rest_framework.py",
    "conf/gemini.py",
    "conf/langfuse.py",
)
