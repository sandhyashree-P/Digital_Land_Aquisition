"""WSGI entry point for production web servers (PythonAnywhere, Gunicorn)."""

from app import app as application

if __name__ == "__main__":
    application.run()
