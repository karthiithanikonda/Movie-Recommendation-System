"""Start the app: python -m backend [--open]"""

import argparse
import os
import socket
import sys
import threading
import webbrowser

import uvicorn

from .config import Settings
from .main import create_app


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m backend")
    parser.add_argument("--open", action="store_true", help="open the app in the browser")
    args = parser.parse_args()
    settings = Settings.load()
    host = os.environ.get("HOST", "127.0.0.1")
    address = f"http://localhost:{settings.port}"

    with socket.socket() as test:
        if test.connect_ex(("127.0.0.1", settings.port)) == 0:
            sys.exit(f"Port {settings.port} is in use. The app may already run at {address}")

    print("Loading movies...", flush=True)
    app = create_app(settings)
    print(f"Open {address}  (close this window or press Ctrl+C to stop)", flush=True)
    if args.open:
        threading.Timer(1.5, webbrowser.open, [address]).start()
    uvicorn.run(app, host=host, port=settings.port, log_level="warning")


if __name__ == "__main__":
    main()
