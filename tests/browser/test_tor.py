"""Opt-in Tor is confined to fresh local Chromium. Failure must leave browsing usable."""
from __future__ import annotations

import socket
import threading
from types import SimpleNamespace

import pytest


@pytest.fixture
def chromium(tmp_path, monkeypatch):
    from browser import launcher, session

    home = tmp_path / "profile"
    home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))
    calls = []

    def launch(key, **kwargs):
        calls.append(kwargs)
        return SimpleNamespace(cdp_url="ws://localhost:1234", pid=42), None

    monkeypatch.setattr(launcher, "launch_chromium", launch)
    monkeypatch.setattr(session, "ensure_screen_for_headed_chromium", lambda: None)
    monkeypatch.setattr(session, "_bot_desktop_target", lambda: None)
    return home / "config.yaml", calls, session._create_chromium_session


def test_proxy_is_opt_in_and_falls_back_without_replaying_a_browser_task(chromium, monkeypatch):
    from browser import tor

    config, launches, create = chromium
    checks = []
    monkeypatch.setattr(tor, "prepare_client", lambda: checks.append(1) or False)
    assert "browser_proxy" not in create("off")
    assert launches == [{}] and not checks
    config.write_text("browser:\n  use_tor: true\n", encoding="utf-8")
    assert "direct" in create("down")["browser_proxy"]
    assert launches[-1] == {} and checks == [1]
    monkeypatch.setattr(tor, "prepare_client", lambda: True)
    assert "fallback" in create("ready")["browser_proxy"]
    flags = launches[-1]["extra_args"]
    assert "--proxy-server=socks5://127.0.0.1:9050,direct://" in flags
    assert len(launches) == 3


def test_local_sidecar_keeps_private_requests_off_the_proxy(chromium, monkeypatch):
    from browser import session, tor

    config, launches, create = chromium
    config.write_text("browser:\n  use_tor: true\n", encoding="utf-8")
    monkeypatch.setattr(tor, "prepare_client", lambda: pytest.fail("unexpected client start"))
    assert "browser_proxy" not in create("internal" + session.LOCAL_SUFFIX)
    assert launches == [{}]


@pytest.mark.parametrize("options", [
    "user_data_dir: existing", "chromium_args: ['--proxy-server=https://other.invalid']",
    "chromium_args: ['--no-proxy-server']", "chromium_args: ['--proxy-pac-url=file:///private']",
])
def test_tor_never_overrides_existing_profiles_or_proxy_policy(chromium, monkeypatch, options):
    from browser import tor

    config, launches, create = chromium
    monkeypatch.setattr(tor, "prepare_client", lambda: pytest.fail("unexpected client start"))
    config.write_text("browser:\n  use_tor: true\n  " + options + "\n", encoding="utf-8")
    assert "browser_proxy" not in create("custom")
    assert "extra_args" not in launches[-1]


@pytest.mark.parametrize(("response", "ready"), [(b"\x05\x00", True), (b"\x05\xff", False), (b"OK", False)])
def test_proxy_requires_a_real_socks5_negotiation(response, ready):
    from browser.tor import socks_ready

    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        server.settimeout(2)
        greetings = []

        def reply():
            with server.accept()[0] as client:
                client.settimeout(2)
                with client.makefile("rb") as stream:
                    greetings.append(stream.read(3))
                client.sendall(response)

        thread = threading.Thread(target=reply)
        thread.start()
        assert socks_ready(server.getsockname()[1]) is ready
        thread.join(timeout=2)
        assert greetings == [b"\x05\x01\x00"]
