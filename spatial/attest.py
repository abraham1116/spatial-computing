"""Signed health attestations with a tamper-evident history.

Turns a `spatial screen` result into a small signed JSON document and chains the documents in an append-only file:
each report carries the hash of the previous one, so removing or editing an old report breaks every later link.

What a signature proves, and what it does not:
- It proves the document was not changed after signing and that whoever signed held the private key.
- It does NOT prove who that is. The public key travels inside the document, so anyone can sign a forged report with a
  key of their own; a verifier must pin the expected public key (`expected_pubkey`) obtained another way.
- It does NOT make the test meaningful. The report says what was run; known-answer screening misses most
  data-dependent silent corruption (ByteDance, OSDI 2026), and every report carries that limit in its own text.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import time
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

SCHEMA = "spatial-attestation/1"
DEFAULT_KEY = Path.home() / ".spatial" / "attest.key"
LIMITS = (
    "Known-answer screening is a first filter: silent data corruption is data- and unit-specific, and synthetic "
    "microbenchmarks miss over 60% of defective GPUs in ByteDance's production study (OSDI 2026).",
    "Executors that share one physical device are not independent: they can agree with each other and all be wrong.",
    "A signature shows integrity, not identity: pin the expected public key.",
)


class AttestError(Exception):
    pass


@dataclass(frozen=True)
class Verified:
    ok: bool
    key_pinned: bool
    reason: str


def _canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def _sha(obj) -> str:
    return hashlib.sha256(_canon(obj)).hexdigest()


def init_key(path: str | Path = DEFAULT_KEY) -> str:
    """Create a private key file readable by its owner only; returns the PUBLIC key (hex). Never overwrites."""
    p = Path(path)
    if p.exists():
        raise AttestError(f"{p} already exists; refusing to overwrite a key")
    p.parent.mkdir(parents=True, exist_ok=True)
    priv = Ed25519PrivateKey.generate()
    raw = priv.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(raw.hex())
    return public_hex(priv)


def load_key(path: str | Path = DEFAULT_KEY) -> Ed25519PrivateKey:
    p = Path(path)
    if not p.exists():
        raise AttestError(f"no key at {p}; run `spatial attest init` first")
    if p.stat().st_mode & 0o077:
        raise AttestError(f"{p} is readable by other users; chmod 600 it")
    return Ed25519PrivateKey.from_private_bytes(bytes.fromhex(p.read_text().strip()))


def public_hex(priv: Ed25519PrivateKey) -> str:
    return priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def build_report(screen_report, *, scope: dict, prev_hash: str | None = None, now: float | None = None) -> dict:
    from . import __version__
    ts = time.time() if now is None else now
    return {
        "schema": SCHEMA, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)), "spatial_version": __version__,
        "host": {"machine": platform.machine(), "system": platform.system(), "python": platform.python_version()},
        "scope": scope,
        "result": {
            "healthy": screen_report.healthy, "reason": screen_report.reason,
            "majority": (screen_report.majority or "")[:16] or None,
            "executors": [{"name": x.name, "status": x.status, "seconds": round(x.seconds, 6), "digest": x.digest[:16], "error": x.error}
                          for x in screen_report.results],
        },
        "limits": list(LIMITS), "prev_hash": prev_hash,
    }


def sign(report: dict, priv: Ed25519PrivateKey) -> dict:
    return {"report": report, "report_sha256": _sha(report), "pubkey": public_hex(priv), "sig": priv.sign(_canon(report)).hex()}


def verify(signed: dict, expected_pubkey: str | None = None) -> Verified:
    try:
        report, pub, sig = signed["report"], signed["pubkey"], signed["sig"]
    except (KeyError, TypeError):
        return Verified(False, False, "not a signed attestation")
    if signed.get("report_sha256") != _sha(report):
        return Verified(False, False, "report hash does not match the report")
    pinned = expected_pubkey is not None
    if pinned and pub != expected_pubkey:
        return Verified(False, True, "signed by a different key than the expected one")
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub)).verify(bytes.fromhex(sig), _canon(report))
    except (InvalidSignature, ValueError):
        return Verified(False, pinned, "signature does not match")
    return Verified(True, pinned, "valid signature" + ("" if pinned else "; signer identity NOT established (pin the public key)"))


def read_history(path: str | Path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            out.append({"corrupt_line": line[:80]})
    return out


def last_hash(path: str | Path) -> str | None:
    h = read_history(path)
    return h[-1].get("report_sha256") if h else None


def append(path: str | Path, signed: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(signed, sort_keys=True) + "\n")


def verify_chain(path: str | Path, expected_pubkey: str | None = None) -> Verified:
    """Every entry validly signed, and each entry's prev_hash equal to the previous entry's hash."""
    entries = read_history(path)
    if not entries:
        return Verified(False, expected_pubkey is not None, "empty or missing history")
    prev = None
    for i, e in enumerate(entries):
        v = verify(e, expected_pubkey) if "report" in e else Verified(False, False, "corrupt line")
        if not v.ok:
            return Verified(False, v.key_pinned, f"entry {i}: {v.reason}")
        if e["report"].get("prev_hash") != prev:
            return Verified(False, v.key_pinned, f"entry {i}: chain broken (an earlier report was removed or edited)")
        prev = e["report_sha256"]
    return Verified(True, expected_pubkey is not None, f"{len(entries)} entries, chain intact")
