"""Run an isolated backend and exercise its built UI in Edge."""
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn


def main():
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ.update(DOCUMIND_DATA=folder, LOCAL_PORT="18946", GEMINI_API_KEY="")
        server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1",
                                               port=18945, log_level="warning"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                if not thread.is_alive():
                    raise RuntimeError("Test API failed to start")
                time.sleep(0.2)
            if not server.started:
                raise RuntimeError("Test API timeout")
            subprocess.run(["node", "smoke.mjs"], cwd=root / "frontend", check=True, timeout=260)
        finally:
            server.should_exit = True
            thread.join(20)


if __name__ == "__main__":
    main()
