from importlib.machinery import SourceFileLoader
from pathlib import Path

app = SourceFileLoader("api_mod", str(Path(__file__).with_name("06_api.py"))).load_module().app
