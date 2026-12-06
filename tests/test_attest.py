"""Signed attestations: integrity yes, identity only when the verifier pins the key."""
import json
import os
import stat

import numpy as np
import pytest

from spatial import attest
from spatial.verify import screen


def good():
    return np.arange(8, dtype="uint32")


def a_report(prev=None, healthy=True):
    r = screen({"a": good, "b": good, "c": good if healthy else (lambda: good() + 1)})
    return attest.build_report(r, scope={"test": "known-answer", "kernel": "t"}, prev_hash=prev, now=1_700_000_000.0)


@pytest.fixture
def key(tmp_path):
    p = tmp_path / "k"
    pub = attest.init_key(p)
    return p, pub


def test_init_key_is_private_and_never_overwrites(tmp_path):
    p = tmp_path / "sub" / "k"
    pub = attest.init_key(p)
    assert len(pub) == 64 and stat.S_IMODE(p.stat().st_mode) == 0o600
    assert pub not in p.read_text()                               # the file holds the private half only
    with pytest.raises(attest.AttestError, match="refusing"):
        attest.init_key(p)


def test_load_key_refuses_a_world_readable_key(key):
    p, _ = key
    os.chmod(p, 0o644)
    with pytest.raises(attest.AttestError, match="readable by other users"):
        attest.load_key(p)
    with pytest.raises(attest.AttestError, match="no key"):
        attest.load_key(p.parent / "missing")


def test_sign_and_verify_round_trip_with_and_without_pinning(key):
    p, pub = key
    s = attest.sign(a_report(), attest.load_key(p))
    v = attest.verify(s)
    assert v.ok and not v.key_pinned and "NOT established" in v.reason
    v = attest.verify(s, pub)
    assert v.ok and v.key_pinned and "NOT" not in v.reason


def test_a_different_key_is_rejected_when_pinned_but_a_forgery_passes_unpinned(key, tmp_path):
    p, pub = key
    forger = tmp_path / "forger"
    attest.init_key(forger)
    forged = attest.sign(a_report(), attest.load_key(forger))
    assert attest.verify(forged).ok                                # integrity only: this is why pinning exists
    v = attest.verify(forged, pub)
    assert not v.ok and "different key" in v.reason


def test_editing_a_signed_report_is_detected(key):
    p, _ = key
    s = attest.sign(a_report(healthy=False), attest.load_key(p))
    assert s["report"]["result"]["healthy"] is False
    s["report"]["result"]["healthy"] = True                        # flip the verdict
    assert not attest.verify(s).ok
    s["report_sha256"] = attest._sha(s["report"])                  # also fix the hash: the signature still fails
    v = attest.verify(s)
    assert not v.ok and "signature" in v.reason


def test_garbage_is_not_an_attestation():
    assert not attest.verify({}).ok and not attest.verify(None).ok and not attest.verify({"report": {}, "pubkey": "zz", "sig": "00"}).ok


def test_report_carries_its_own_limits_and_scope(key):
    r = a_report()
    assert r["schema"] == attest.SCHEMA and r["scope"]["kernel"] == "t"
    assert any("60%" in x for x in r["limits"]) and any("independent" in x for x in r["limits"])
    assert [x["status"] for x in r["result"]["executors"]] == ["ok", "ok", "ok"]
    assert "hostname" not in json.dumps(r) and "user" not in r["host"]


def test_history_chain_intact_then_broken_by_removing_or_editing(key, tmp_path):
    p, pub = key
    priv, h = attest.load_key(p), tmp_path / "h.jsonl"
    for _ in range(3):
        attest.append(h, attest.sign(a_report(prev=attest.last_hash(h)), priv))
    v = attest.verify_chain(h, pub)
    assert v.ok and v.key_pinned and "3 entries" in v.reason
    lines = h.read_text().splitlines()
    h2 = tmp_path / "removed.jsonl"
    h2.write_text("\n".join([lines[0], lines[2]]) + "\n")           # drop the middle report
    v = attest.verify_chain(h2, pub)
    assert not v.ok and "chain broken" in v.reason and "entry 1" in v.reason
    h3 = tmp_path / "edited.jsonl"
    e = json.loads(lines[1])
    e["report"]["result"]["healthy"] = False
    h3.write_text("\n".join([lines[0], json.dumps(e), lines[2]]) + "\n")
    assert not attest.verify_chain(h3, pub).ok
    assert not attest.verify_chain(tmp_path / "none.jsonl").ok


def test_chain_rejects_a_foreign_signer_in_the_middle(key, tmp_path):
    p, pub = key
    other = tmp_path / "other"
    attest.init_key(other)
    h = tmp_path / "h.jsonl"
    attest.append(h, attest.sign(a_report(), attest.load_key(p)))
    attest.append(h, attest.sign(a_report(prev=attest.last_hash(h)), attest.load_key(other)))
    assert attest.verify_chain(h).ok                               # unpinned: integrity only
    v = attest.verify_chain(h, pub)
    assert not v.ok and "entry 1" in v.reason


def test_cli_end_to_end_init_run_verify_chain(tmp_path, capsys):
    from spatial.cli import main
    k, out, hist = str(tmp_path / "k"), str(tmp_path / "r.json"), str(tmp_path / "h.jsonl")
    seen = []

    def run(*argv):
        code = main(list(argv))
        o = capsys.readouterr()
        seen.append(o.out + o.err)
        return code, o.out
    code, text = run("attest", "init", "--key", k)
    assert code == 0
    pub = text.split("Public key (share this one): ")[1].strip()
    assert run("attest", "init", "--key", k)[0] == 1                # never overwrites
    for _ in range(2):
        code, text = run("attest", "run", "--key", k, "--out", out, "--history", hist, "--devices", "cpu,cpu,cpu", "--n", "16", "--params", '{"limit":100}')
        assert code == 0 and "HEALTHY" in text
    assert run("attest", "verify", out, "--pubkey", pub)[0] == 0
    assert run("attest", "chain", hist, "--pubkey", pub)[0] == 0
    assert run("attest", "verify", out, "--pubkey", "00" * 32)[0] == 1
    assert run("attest", "verify")[0] == 1
    assert run("attest", "run", "--key", str(tmp_path / "nokey"))[0] == 1
    private = open(k).read().strip()
    assert len(private) == 64 and all(private not in s for s in seen)   # the private key is never printed
