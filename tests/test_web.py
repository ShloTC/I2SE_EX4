import json
import threading
import urllib.error
import urllib.request

import pytest

from racer.web.server import RunManager, make_server


def test_manager_runs_and_stops():
    entered = threading.Event()

    def run(event, on_frame):
        entered.set()
        event.wait(2)
        return "operator stop"

    manager = RunManager(run)
    assert manager.start()
    assert entered.wait(2)
    assert not manager.start()
    manager.stop()
    manager.wait(2)
    assert manager.status()["state"] == "stopped"


def test_manager_reports_failure():
    def fail(event, on_frame):
        raise ValueError("bad input")

    manager = RunManager(fail)
    manager.start()
    manager.wait(2)
    assert manager.status()["state"] == "fault"
    assert manager.status()["error"] == "bad input"


def test_server_requires_token():
    with pytest.raises(ValueError):
        make_server(("127.0.0.1", 0), "", RunManager(None))


def test_http_auth():
    manager = RunManager(lambda event, callback: "end of source")
    server = make_server(("127.0.0.1", 0), "a-long-test-token", manager)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/status"
    try:
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(url, timeout=2)
        assert error.value.code == 401
        request = urllib.request.Request(url, headers={"Authorization": "Bearer a-long-test-token"})
        with urllib.request.urlopen(request, timeout=2) as response:
            assert json.load(response)["state"] == "stopped"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)

