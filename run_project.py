"""Start the MCP tool server in the background, then run the terminal agent."""

import socket
import subprocess
import sys
import time
from pathlib import Path

import agent


BASE_DIR = Path(__file__).parent
PORT = 3000


def server_is_ready() -> bool:
    with socket.socket() as connection:
        return connection.connect_ex(("127.0.0.1", PORT)) == 0


def main() -> None:
    if server_is_ready():
        print(f"Using the MCP server already running on port {PORT}.")
        agent.main()
        return

    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    server = subprocess.Popen(
        [sys.executable, str(BASE_DIR / "server.py")],
        cwd=BASE_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
    )

    try:
        for _ in range(30):
            if server_is_ready():
                agent.main()
                return
            if server.poll() is not None:
                raise RuntimeError("MCP server could not start.")
            time.sleep(0.25)
        raise RuntimeError("MCP server startup timed out.")
    finally:
        server.terminate()
        server.wait(timeout=5)


if __name__ == "__main__":
    main()
