import os
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.security.quantum_guardian import Monitor, crypto_self_test, install_guardian


class GuardianTests(unittest.TestCase):
    def test_actual_pqc_and_tamper(self):
        report = crypto_self_test()
        self.assertTrue(report["ok"])
        self.assertTrue(report["tamper_rejected"])
        self.assertFalse(report["production_data_migrated"])

    def test_expiration_and_threshold(self):
        clock = [0]
        monitor = Monitor(lambda: clock[0])
        for _ in range(20):
            monitor.record(401)
        self.assertEqual(monitor.status()["alerts"][0]["status"], 401)
        clock[0] = 60
        self.assertEqual(monitor.status()["alerts"], [])

    def test_bounded(self):
        monitor = Monitor()
        for _ in range(1200):
            monitor.record(429)
        self.assertEqual(monitor.status()["counts"]["429"], 1000)

    def test_owner_and_key_required(self):
        app = FastAPI()
        install_guardian(app, lambda request: request.headers.get("x-test-owner") == "true")
        client = TestClient(app)
        with patch.dict(os.environ, {"AXYNTORA_MASTER_ADMIN_KEY": "test-only"}):
            self.assertEqual(client.get("/quantum-guardian/status").status_code, 403)
            self.assertEqual(client.get("/quantum-guardian/status", headers={"x-master-admin-key":"test-only"}).status_code, 403)
            headers = {"x-master-admin-key":"test-only", "x-test-owner":"true"}
            self.assertEqual(client.get("/quantum-guardian/status", headers=headers).status_code, 200)
            self.assertTrue(client.post("/quantum-guardian/self-test", headers=headers).json()["ok"])

    def test_health_marker(self):
        app = FastAPI()
        @app.get("/health")
        def health():
            return {"status": "ok"}
        install_guardian(app, lambda request: False)
        self.assertEqual(TestClient(app).get("/health").headers["X-Axyntora-Guardian"], "0.1.0")


if __name__ == "__main__":
    unittest.main()
