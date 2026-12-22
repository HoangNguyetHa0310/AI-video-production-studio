"""Check the launch address before FastAPI startup can mark running jobs interrupted."""
import errno
import http.client
import json
import socket
import sys


def studio_running(host: str, port: int) -> bool:
    client = http.client.HTTPConnection(host, port, timeout=4)
    try:
        client.request("GET", "/api/health")
        response = client.getresponse()
        if response.status != 200:
            return False
        data = json.loads(response.read(128 * 1024))
        return (isinstance(data, dict) and data.get("ok") is True
                and {"llm", "voices", "languages", "mflux"} <= data.keys())
    except (OSError, http.client.HTTPException, ValueError):
        return False
    finally:
        client.close()


def check_port(host: str, port: int) -> str:
    target = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
    url = f"http://[{target}]:{port}" if ":" in target else f"http://{target}:{port}"
    try:
        family = socket.AF_INET6 if ":" in host else socket.AF_INET
        with socket.create_server((host, port), family=family):
            return ""
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
    if studio_running(target, port):
        return f"CineBoard Studio đang chạy tại {url}. Bạn có thể mở đường dẫn này."
    raise SystemExit(f"Cổng {port} trên {host} đang bận. Không xác nhận được CineBoard Studio. "
                     "Hãy kiểm tra tiến trình đang dùng cổng trước khi chạy lại.")


if __name__ == "__main__":
    try:
        print(check_port(sys.argv[1], int(sys.argv[2])))
    except (ValueError, OverflowError, OSError) as exc:
        sys.exit(f"Không mở được địa chỉ {sys.argv[1]} trên cổng {sys.argv[2]} ({exc}).")
