import threading
import time
from concurrent.futures import ThreadPoolExecutor

from osmtest.app import LazyApplication


def test_lazy_application_initializes_once_across_threads(monkeypatch):
    calls = 0
    calls_lock = threading.Lock()

    def fake_create_app():
        nonlocal calls
        with calls_lock:
            calls += 1
        time.sleep(0.05)

        def wsgi_app(environ, start_response):
            start_response("200 OK", [])
            return [b"ok"]

        return wsgi_app

    monkeypatch.setattr("osmtest.app.create_app", fake_create_app)
    application = LazyApplication()
    barrier = threading.Barrier(8)

    def call_application(_):
        barrier.wait()
        response = application({}, lambda status, headers: None)
        return b"".join(response)

    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(call_application, range(8)))

    assert responses == [b"ok"] * 8
    assert calls == 1
