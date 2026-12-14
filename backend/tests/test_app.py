from __future__ import annotations

import json
import threading
import unittest
from http.client import HTTPConnection

from backend.app import build_server
from backend.vbox import HostInfo


class FakeVBox:
    def host_info(self) -> HostInfo:
        return HostInfo("x86_64", 4, 8192, False, None, None, None)

    def list_vms(self) -> list[dict[str, object]]:
        return []


class ApiTests(unittest.TestCase):
    def test_server_refuses_non_loopback_bind(self) -> None:
        with self.assertRaisesRegex(ValueError, "الجهاز المحلي"):
            build_server("0.0.0.0", 0, FakeVBox())  # type: ignore[arg-type]

    def test_health_and_host_endpoints(self) -> None:
        server = build_server("127.0.0.1", 0, FakeVBox())  # type: ignore[arg-type]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            connection = HTTPConnection("127.0.0.1", port, timeout=3)
            connection.request("GET", "/api/v1/health")
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            self.assertTrue(json.loads(response.read())["ok"])
            connection.request("GET", "/api/v1/host")
            response = connection.getresponse()
            host = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(host["hostArchitecture"], "x86_64")
            self.assertFalse(host["vboxAvailable"])
            connection.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
