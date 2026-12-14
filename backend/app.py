from __future__ import annotations

import argparse
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import unquote, urlparse

from backend.vbox import VBoxClient, VBoxError


LOG = logging.getLogger("digita-vm")
ALLOWED_ORIGINS = {"http://127.0.0.1:5173", "http://localhost:5173"}
MAX_BODY_BYTES = 64 * 1024


class ApiHandler(BaseHTTPRequestHandler):
    server_version = "DigitaVM/0.1"
    vbox: VBoxClient

    def log_message(self, format_string: str, *args: object) -> None:
        LOG.info("%s - %s", self.address_string(), format_string % args)

    def end_headers(self) -> None:
        origin = self.headers.get("Origin")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        if self.headers.get("Origin") not in ALLOWED_ORIGINS:
            self._json(403, {"error": "Origin not allowed"})
            return
        self._json(204, {})

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        try:
            if path == "/api/v1/health":
                self._json(200, {"ok": True, "service": "Digita VM"})
            elif path == "/api/v1/host":
                self._json(200, self.vbox.host_info().to_dict())
            elif path == "/api/v1/vms":
                self._json(200, {"items": self.vbox.list_vms()})
            else:
                self._json(404, {"error": "Not found"})
        except VBoxError as error:
            self._json(503, {"error": str(error)})
        except Exception:
            LOG.exception("Unhandled GET API failure")
            self._json(500, {"error": "حدث خطأ داخلي أثناء قراءة بيانات VirtualBox."})

    def do_POST(self) -> None:
        origin = self.headers.get("Origin")
        if origin and origin not in ALLOWED_ORIGINS:
            self._json(403, {"error": "Origin not allowed"})
            return
        path = urlparse(self.path).path
        try:
            if path == "/api/v1/vms":
                payload = self._read_json()
                machine = self.vbox.create_vm(payload)
                self._json(201, {"item": machine})
                return
            match = re.fullmatch(r"/api/v1/vms/([^/]+)/(start|stop)", path)
            if match:
                name = unquote(match.group(1))
                action = match.group(2)
                if action == "start":
                    self.vbox.start_vm(name)
                    message = "بدأ تشغيل الآلة."
                else:
                    self.vbox.stop_vm(name)
                    message = "أُرسل طلب إيقاف آمن إلى نظام الضيف."
                self._json(200, {"message": message})
                return
            self._json(404, {"error": "Not found"})
        except VBoxError as error:
            self._json(400, {"error": str(error)})
        except (ValueError, json.JSONDecodeError) as error:
            self._json(400, {"error": str(error) or "بيانات JSON غير صالحة."})
        except Exception:
            LOG.exception("Unhandled POST API failure")
            self._json(500, {"error": "حدث خطأ داخلي أثناء تنفيذ طلب VirtualBox."})

    def _read_json(self) -> dict[str, Any]:
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            raise ValueError("يجب إرسال البيانات بصيغة JSON.")
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("حجم الطلب غير صالح.") from error
        if content_length < 1 or content_length > MAX_BODY_BYTES:
            raise ValueError("حجم الطلب غير صالح أو أكبر من الحد المسموح.")
        raw = self.rfile.read(content_length)
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("بيانات JSON غير صالحة.") from error
        if not isinstance(value, dict):
            raise ValueError("يجب أن تكون بيانات الطلب كائنًا بصيغة JSON.")
        return value

    def _json(self, status: int, payload: dict[str, Any]) -> None:
        body = b"" if status == 204 else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        if status != 204:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if status != 204:
            self.wfile.write(body)


def build_server(host: str = "127.0.0.1", port: int = 8765, vbox: VBoxClient | None = None) -> ThreadingHTTPServer:
    if host != "127.0.0.1":
        raise ValueError("لأسباب أمنية، لا يستمع Digita VM إلا على الجهاز المحلي.")
    server = ThreadingHTTPServer((host, port), ApiHandler)
    server.daemon_threads = True
    server.RequestHandlerClass.vbox = vbox or VBoxClient()
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Digita VM local VirtualBox manager API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    server = build_server(args.host, args.port)
    LOG.info("Digita VM API ready at http://%s:%s", args.host, args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOG.info("Stopping Digita VM API")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
