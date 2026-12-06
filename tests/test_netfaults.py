"""G-7 / G-8: network faults and an authenticated flood. The faults are SIMULATED at the TCP level by a loopback
proxy (added latency, a cut connection, a black hole); no real lossy link, no real partition between machines.
Pass = clean errors instead of hangs, the server keeps answering honest clients, quotas hold under concurrency."""
import socket
import threading
import time

import pytest

from spatial.compute.worker import serve as serve_worker
from spatial.core import auth
from spatial.core.ledger import Ledger
from spatial.core.protocol import RpcClient, RpcServer

TOKEN = b"n" * 32


class ChaosProxy:
    """Forwards TCP to `target`, optionally delaying each chunk, cutting after N bytes server->client, or black-holing."""

    def __init__(self, target, delay_s=0.0, cut_after=None, blackhole=False):
        self.target, self.delay_s, self.cut_after, self.blackhole = target, delay_s, cut_after, blackhole
        self.lsock = socket.socket()
        self.lsock.bind(("127.0.0.1", 0))
        self.lsock.listen(16)
        self.port = self.lsock.getsockname()[1]
        self._closed = threading.Event()
        self._held = []
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while not self._closed.is_set():
            try:
                c, _ = self.lsock.accept()
            except OSError:
                return
            if self.blackhole:
                self._held.append(c)                              # accepted, never forwarded, never answered
                continue
            up = socket.create_connection(("127.0.0.1", self.target))
            threading.Thread(target=self._pump, args=(c, up, None), daemon=True).start()
            threading.Thread(target=self._pump, args=(up, c, self.cut_after), daemon=True).start()

    def _pump(self, a, b, budget):
        sent = 0
        try:
            while d := a.recv(65536):
                if self.delay_s:
                    time.sleep(self.delay_s)
                if budget is not None and sent + len(d) > budget:
                    b.sendall(d[:max(0, budget - sent)])
                    break                                         # cut mid-stream
                b.sendall(d)
                sent += len(d)
        except OSError:
            pass
        finally:
            for s in (a, b):
                try:
                    s.shutdown(socket.SHUT_RDWR)                      # on Linux close() alone does not wake a thread blocked in recv()
                except OSError:
                    pass
                try:
                    s.close()
                except OSError:
                    pass

    def stop(self):
        self._closed.set()
        for s in [self.lsock, *self._held]:
            try:
                s.close()
            except OSError:
                pass


@pytest.fixture
def srv():
    s = RpcServer(lambda h, b: ({"pong": True, "echo": h.get("x")}, b), token=TOKEN, handshake_timeout_s=1.0, max_connections=64).start()
    yield s
    s.stop()


def alive(s) -> bool:
    c = RpcClient("127.0.0.1", s.port, TOKEN, timeout=5)
    try:
        return c.call({"op": "ping"})[0]["pong"]
    finally:
        c.close()


def test_added_latency_slows_calls_but_results_stay_correct(srv):
    p = ChaosProxy(srv.port, delay_s=0.03)
    try:
        c = RpcClient("127.0.0.1", p.port, TOKEN, timeout=10)
        t0 = time.time()
        for i in range(5):
            assert c.call({"op": "x", "x": i}, b"payload")[0]["echo"] == i
        assert time.time() - t0 > 0.15                              # the delay is really being applied
        c.close()
    finally:
        p.stop()
    assert alive(srv)


@pytest.mark.parametrize("cut_after", [10, 60, 200])
def test_a_connection_cut_mid_stream_gives_a_clean_error_and_never_a_hang(srv, cut_after):
    p = ChaosProxy(srv.port, cut_after=cut_after)
    t0 = time.time()
    try:
        with pytest.raises((ConnectionError, OSError, RuntimeError, ValueError)):
            c = RpcClient("127.0.0.1", p.port, TOKEN, timeout=5)
            for _ in range(5):
                c.call({"op": "x"}, b"y" * 64)
    finally:
        p.stop()
    assert time.time() - t0 < 5                                     # failed fast, did not wait for the timeout
    assert alive(srv)                                               # the server shrugged it off


def test_a_black_hole_ends_at_the_client_timeout_and_leaves_the_server_untouched(srv):
    p = ChaosProxy(srv.port, blackhole=True)
    t0 = time.time()
    try:
        with pytest.raises((socket.timeout, TimeoutError, ConnectionError, OSError)):
            RpcClient("127.0.0.1", p.port, TOKEN, timeout=1.0)
    finally:
        p.stop()
    assert 0.8 < time.time() - t0 < 4
    assert alive(srv)


def test_service_resumes_when_the_partition_heals(srv):
    bad = ChaosProxy(srv.port, blackhole=True)
    with pytest.raises((socket.timeout, TimeoutError, ConnectionError, OSError)):
        RpcClient("127.0.0.1", bad.port, TOKEN, timeout=0.5)
    bad.stop()
    good = ChaosProxy(srv.port)                                     # the link comes back
    try:
        c = RpcClient("127.0.0.1", good.port, TOKEN, timeout=5)
        assert c.call({"op": "x", "x": 7})[0]["echo"] == 7
        c.close()
    finally:
        good.stop()


def test_many_half_open_connections_do_not_exhaust_the_server(srv):
    socks = [socket.create_connection(("127.0.0.1", srv.port)) for _ in range(40)]   # connect, then say nothing
    time.sleep(1.6)                                                 # past the 1 s handshake timeout: they are dropped
    assert alive(srv)
    for s in socks:
        s.close()


def test_an_authenticated_flood_over_many_connections_cannot_exceed_its_quota(tmp_path):
    """G-8: 16 connections x 20 calls against a token limited to 40 operations."""
    az = auth.Authorizer(b"m" * 32, Ledger(tmp_path / "audit.jsonl"))
    srv = serve_worker(None, authorizer=az).start()
    try:
        flooder = az.issue("flooder", ["*"], ttl_s=60, max_ops=40).encode()
        outcome = {"ok": 0, "quota": 0, "other": 0}
        lock = threading.Lock()

        def hammer():
            try:
                c = RpcClient("127.0.0.1", srv.port, flooder, timeout=20)
            except Exception:
                with lock:
                    outcome["other"] += 20
                return
            for _ in range(20):
                try:
                    c.call({"op": "ping"})
                    k = "ok"
                except RuntimeError as e:
                    k = "quota" if "QuotaExceeded" in str(e) else "other"
                except Exception:
                    k = "other"
                with lock:
                    outcome[k] += 1
            c.close()
        ts = [threading.Thread(target=hammer) for _ in range(16)]
        [t.start() for t in ts]
        [t.join(60) for t in ts]
        assert sum(outcome.values()) == 320
        assert outcome == {"ok": 40, "quota": 280, "other": 0}, outcome   # exactly the quota, no race let extra calls through
        root = RpcClient("127.0.0.1", srv.port, az.issue("honest", ["*"], ttl_s=60).encode(), timeout=10)
        assert root.call({"op": "ping"})[0]["ok"]                    # an honest tenant is still served
        root.close()
    finally:
        srv.stop()
    assert Ledger(tmp_path / "audit.jsonl").verify() == (True, None)   # the audit trail survived concurrent writers
