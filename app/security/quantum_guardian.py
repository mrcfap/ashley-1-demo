"""Quantum Guardian v0.1: passive security telemetry and a real PQC self-test.

No external probing, no automated containment, no production key migration.
"""
from collections import deque
from threading import Lock
from time import monotonic
import hmac
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

VERSION = "0.1.0"
CONTEXT = b"axyntora-quantum-guardian-selftest-v1"


def crypto_self_test():
    """Exercise actual NIST primitives with fresh, ephemeral test keys."""
    from cryptography.exceptions import InvalidSignature, InvalidTag
    from cryptography.hazmat.primitives.asymmetric import mlkem, mldsa
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    from cryptography.hazmat.primitives import hashes

    recipient = mlkem.MLKEM768PrivateKey.generate()
    received_secret, ciphertext = recipient.public_key().encapsulate()
    derived_secret = recipient.decapsulate(ciphertext)
    if not hmac.compare_digest(received_secret, derived_secret):
        raise RuntimeError("KEM self-test failed")

    def key(secret):
        return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                    info=CONTEXT).derive(secret)

    nonce = os.urandom(12)
    message = b"synthetic Axyntora laboratory message"
    encrypted = AESGCM(key(received_secret)).encrypt(nonce, message, CONTEXT)
    signer = mldsa.MLDSA65PrivateKey.generate()
    signed = ciphertext + nonce + encrypted
    signature = signer.sign(signed, context=CONTEXT)
    signer.public_key().verify(signature, signed, context=CONTEXT)
    if AESGCM(key(derived_secret)).decrypt(nonce, encrypted, CONTEXT) != message:
        raise RuntimeError("AEAD self-test failed")
    try:
        signer.public_key().verify(signature, signed + b"!", context=CONTEXT)
    except InvalidSignature:
        pass
    else:
        raise RuntimeError("Signature accepted modified data")
    try:
        AESGCM(key(derived_secret)).decrypt(nonce, encrypted + b"!", CONTEXT)
    except InvalidTag:
        pass
    else:
        raise RuntimeError("AEAD accepted modified data")
    return {"ok": True, "algorithms": ["ML-KEM-768", "ML-DSA-65", "HKDF-SHA256", "AES-256-GCM"],
            "scope": "ephemeral_synthetic_self_test", "production_data_migrated": False,
            "tamper_rejected": True}


class Monitor:
    """Bounded process-local counts; never records IPs, identities or bodies."""
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.lock = Lock()
        self.events = {code: deque(maxlen=1000) for code in (401, 403, 429, 500)}
        self.thresholds = {401: 20, 403: 20, 429: 10, 500: 10}

    def record(self, status):
        status = 500 if status >= 500 else status
        if status in self.events:
            with self.lock:
                self.events[status].append(self.clock())

    def status(self):
        with self.lock:
            now = self.clock()
            counts = {}
            for code, events in self.events.items():
                while events and now - events[0] >= 60:
                    events.popleft()
                counts[str(code)] = len(events)
        alerts = [{"status": code, "count": counts[str(code)],
                   "recommendation": "review_events_and_request_owner_approval"}
                  for code, threshold in self.thresholds.items()
                  if counts[str(code)] >= threshold]
        return {"version": VERSION, "mode": "observe_only", "window_seconds": 60,
                "counts": counts, "alerts": alerts, "scope": "local_process",
                "automatic_containment": False, "retention": "in_memory_only"}


def install_guardian(app: FastAPI, owner_check):
    """Install on the existing authenticated application, not a public service."""
    if getattr(app.state, "quantum_guardian_installed", False):
        return
    monitor = Monitor()
    app.state.quantum_guardian_installed = True

    def require_owner(request):
        key = os.getenv("AXYNTORA_MASTER_ADMIN_KEY", "")
        supplied = request.headers.get("x-master-admin-key", "")
        if not key or not hmac.compare_digest(key.encode(), supplied.encode()) or not owner_check(request):
            raise HTTPException(403, "Acesso restrito ao proprietário.")

    @app.middleware("http")
    async def guardian_monitor(request, call_next):
        try:
            response = await call_next(request)
        except Exception:
            monitor.record(500)
            raise
        monitor.record(response.status_code)
        if request.url.path == "/health":
            response.headers["X-Axyntora-Guardian"] = VERSION
        return response

    @app.get("/quantum-guardian/status", include_in_schema=False)
    def status(request: Request):
        require_owner(request)
        return monitor.status()

    @app.post("/quantum-guardian/self-test", include_in_schema=False)
    def self_test(request: Request):
        require_owner(request)
        try:
            return crypto_self_test()
        except Exception:
            return JSONResponse({"ok": False, "scope": "self_test", "error": "cryptographic_backend_unavailable_or_failed"}, status_code=503)
