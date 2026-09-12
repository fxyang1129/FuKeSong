# -*- coding: utf-8 -*-
"""Portable PauseLab client launcher without Tk/Tcl dependencies."""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import socket
import sys
import tempfile
import threading
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


APP_NAME = "PauseLab"
DEFAULT_SERVER_URL = "https://app.pauselab.dpdns.org"
ELDER_PORT = 18765
FAMILY_PORT = 18766


def resource_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parents[1]


def app_data_dir() -> Path:
    candidates = [
        Path(os.getenv("APPDATA") or Path.home()) / APP_NAME,
        Path(tempfile.gettempdir()) / APP_NAME,
    ]
    for path in candidates:
        try:
            path.mkdir(parents=True, exist_ok=True)
            return path
        except OSError:
            continue
    raise PermissionError("无法创建 PauseLab 配置目录")


def config_file() -> Path:
    return app_data_dir() / "client.json"


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def bundled_server_url() -> str:
    root = resource_root()
    data = load_json(root / "build_config.json")
    if not data:
        data = load_json(root / ".build_config.json")
    return str(data.get("server_url") or "").strip()


def load_server_url() -> str:
    saved = str(load_json(config_file()).get("server_url") or "").strip()
    return saved or bundled_server_url() or DEFAULT_SERVER_URL


def save_server_url(url: str) -> None:
    try:
        config_file().write_text(
            json.dumps({"server_url": url}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


def normalize_server_url(value: str) -> str:
    value = value.strip().rstrip("/")
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("服务器地址必须类似 https://app.pauselab.dpdns.org")
    return value


def check_server(url: str) -> tuple[bool, str]:
    try:
        target = f"{url.rstrip('/')}/api/v1/health"
        with urllib.request.urlopen(target, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if response.status == 200 and int(payload.get("code", -1)) == 0:
            detail = (payload.get("data") or {}).get("detail") or "服务正常"
            return True, str(detail)
        return False, f"服务器返回异常：HTTP {response.status}"
    except Exception as exc:  # noqa: BLE001
        return False, f"无法连接服务器：{exc}"


class LocalHandler(BaseHTTPRequestHandler):
    role = "elder"
    server_url = DEFAULT_SERVER_URL
    local_port = ELDER_PORT

    def log_message(self, format, *args):  # noqa: A002
        return

    def _send_bytes(self, data: bytes, content_type: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _safe_resource(self, relative: str) -> Path | None:
        root = resource_root().resolve()
        target = (root / relative).resolve()
        if root not in target.parents and target != root:
            return None
        return target if target.is_file() else None

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        if path == "/__pauselab__/health":
            payload = json.dumps({
                "ok": True,
                "role": self.role,
                "server_url": self.server_url,
                "port": self.local_port,
            }, ensure_ascii=False).encode("utf-8")
            self._send_bytes(payload, "application/json; charset=utf-8")
            return
        if path in ("/", "/index.html"):
            index = self._safe_resource(f"web/{self.role}/index.html")
            if not index:
                self.send_error(404)
                return
            html = index.read_text(encoding="utf-8")
            injection = (
                f'<script>window.PAUSE_SERVER_URL={json.dumps(self.server_url)};'
                f'window.PAUSE_DESKTOP="1";</script>\n'
            )
            html = html.replace('<script>window.PAUSE_ROLE', injection + '<script>window.PAUSE_ROLE', 1)
            self._send_bytes(html.encode("utf-8"), "text/html; charset=utf-8")
            return
        if path.startswith("/web-common/"):
            target = self._safe_resource("web" + path)
        elif path.startswith("/favicon.ico"):
            self.send_response(204)
            self.end_headers()
            return
        else:
            self.send_error(404)
            return
        if not target:
            self.send_error(404)
            return
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self._send_bytes(target.read_bytes(), content_type)


def local_server_available(port: int, role: str) -> bool:
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/__pauselab__/health",
            timeout=0.6,
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return bool(payload.get("ok") and payload.get("role") == role)
    except Exception:
        return False


def port_available(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def create_local_server(role: str, server_url: str) -> tuple[ThreadingHTTPServer, str]:
    base_port = ELDER_PORT if role == "elder" else FAMILY_PORT
    for port in range(base_port, base_port + 10):
        if local_server_available(port, role):
            return None, f"http://127.0.0.1:{port}/"
        if not port_available(port):
            continue
        handler = type("RoleHandler", (LocalHandler,), {
            "role": role,
            "server_url": server_url,
            "local_port": port,
        })
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), handler)
        except OSError:
            continue
        return server, f"http://127.0.0.1:{port}/"
    raise RuntimeError("无法启动本机客户端服务，请关闭其他 PauseLab 窗口后重试。")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--role", choices=("elder", "family"))
    parser.add_argument("--server-url", default="")
    parser.add_argument("--no-browser", action="store_true")
    return parser.parse_args()


def detect_role(args: argparse.Namespace) -> str:
    if args.role:
        return args.role
    name = Path(sys.executable).stem.lower()
    return "family" if "family" in name else "elder"


def main() -> int:
    args = parse_args()
    role = detect_role(args)
    server_url = normalize_server_url(args.server_url or load_server_url())
    if args.server_url:
        save_server_url(server_url)

    ok, detail = check_server(server_url)
    print(f"[PauseLab] 服务器检查：{'正常' if ok else detail}", flush=True)

    server, local_url = create_local_server(role, server_url)
    if server is None:
        print(f"[PauseLab] 客户端已在运行：{local_url}", flush=True)
        if not args.no_browser:
            webbrowser.open(local_url)
        return 0

    label = "老人端" if role == "elder" else "家人端"
    print(f"[PauseLab] {label}已启动", flush=True)
    print(f"服务器：{server_url}", flush=True)
    print(f"本机页面：{local_url}", flush=True)
    print("关闭此窗口即可退出客户端。", flush=True)
    if not args.no_browser:
        webbrowser.open(local_url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
