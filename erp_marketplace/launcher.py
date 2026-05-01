import os
import socket
import threading
import time
import webbrowser
from pathlib import Path

from waitress import serve

from . import create_app

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8787


def resolve_data_dir() -> Path:
    override = os.environ.get("NEOKART_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()

    if os.name == "nt":
        local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return local_app_data / "Neokart"

    return Path.cwd() / "instance"


def find_open_port(host: str, preferred_port: int) -> int:
    for offset in range(20):
        candidate = preferred_port + offset
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.2)
            if sock.connect_ex((host, candidate)) != 0:
                return candidate
    raise RuntimeError("Unable to find an open local port for Neokart.")


def build_runtime_app():
    data_dir = resolve_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ["NEOKART_DATA_DIR"] = str(data_dir)
    return create_app({"DATABASE": str(data_dir / "retail_erp.sqlite")})


def main(open_browser: bool = True):
    host = os.environ.get("NEOKART_HOST", DEFAULT_HOST)
    preferred_port = int(os.environ.get("NEOKART_PORT", DEFAULT_PORT))
    port = find_open_port(host, preferred_port)
    app = build_runtime_app()
    home_url = f"http://{host}:{port}/"

    if open_browser:
        threading.Thread(
            target=_delayed_browser_open,
            args=(home_url,),
            daemon=True,
        ).start()

    serve(app, host=host, port=port, threads=8)


def _delayed_browser_open(url: str):
    time.sleep(1.2)
    webbrowser.open(url)
