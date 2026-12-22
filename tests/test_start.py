"""Exercise the shell launcher without touching projects or starting another worker."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer


class LaunchTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.folder / "backend").mkdir()
        for name in ("start.sh", "backend/check_port.py"):
            shutil.copy2(root / name, self.folder / name)

    def launch(self, port):
        env = dict(os.environ, HOST="127.0.0.1", PORT=str(port),
                   VENV_BIN=str(Path(sys.executable).parent), UVICORN_BIN="/bin/echo")
        return subprocess.run(["bash", "start.sh"], env=env, cwd=self.folder, timeout=8,
                              capture_output=True, text=True)

    def test_free_port_starts_server(self):
        with socket.create_server(("127.0.0.1", 0)) as listener:
            port = listener.getsockname()[1]
        result = self.launch(port)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"backend.main:app --host 127.0.0.1 --port {port}", result.stdout)

    def test_repeated_launch_skips_startup_and_rejects_other_apps(self):
        class Health(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200 if self.path == "/api/health" else 404)
                self.end_headers()
                self.wfile.write(json.dumps(self.server.payload).encode())

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Health) as server:
            port = server.server_port
            thread = threading.Thread(target=server.serve_forever, args=(.05,), daemon=True)
            thread.start()
            try:
                server.payload = dict(ok=True, llm={"online": False}, voices=[], languages=[], mflux={})
                result = self.launch(port)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"đang chạy tại http://127.0.0.1:{port}", result.stdout)
                self.assertNotIn("backend.main:app", result.stdout)
                server.payload = {"ok": True}
                result = self.launch(port)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("đang bận", result.stderr)
                self.assertNotIn("backend.main:app", result.stdout)
            finally:
                server.shutdown()
                thread.join()
