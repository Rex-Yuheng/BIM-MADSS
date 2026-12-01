"""The new prepare route forwards only through the retained browser facade."""
import json
import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from .api import install_routes


class PrepareApiTests(unittest.TestCase):
    def test_prepare_route_forwards_exact_payload_and_rejects_external_origin(self):
        calls = []
        def transport(path, raw=None):
            calls.append((path, raw))
            return 202, {"status": "pending", "fixture_only": True}
        command = {"schema_version": "explicit-web-route-fixture/1.0", "request_id": "TEST_ONLY_WEB"}
        app = install_routes(FastAPI(), transport=transport)
        with TestClient(app) as client:
            response = client.post("/api/material-pipeline/diagnostics/prepare", json=command)
            self.assertEqual(response.status_code, 202)
            self.assertEqual(calls[0][0], "/material-pipeline/diagnostics/prepare")
            self.assertEqual(json.loads(calls[0][1]), command)
            self.assertEqual(client.post("/api/material-pipeline/diagnostics/prepare", json=command,
                headers={"origin": "https://EXTERNAL_INVALID.example"}).status_code, 422)
            self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
