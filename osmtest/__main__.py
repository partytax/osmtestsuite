import os

from .app import create_app


if __name__ == "__main__":
    create_app().run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        server="wsgiref",
        debug=os.environ.get("APP_ENV") != "production",
    )
