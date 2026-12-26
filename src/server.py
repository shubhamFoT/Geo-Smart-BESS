"""ASGI entry point shared by Uvicorn, CI and Docker."""
from importlib import import_module

app = import_module("src.06_api").app
