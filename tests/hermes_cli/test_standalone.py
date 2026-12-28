"""Provider setup and resolution in an empty, isolated home."""

from io import BytesIO

import pytest

from hermes_cli import anon_auth, auth, model_catalog, models, setup_quick
from hermes_cli.config import load_config
from hermes_cli.main_provider_setup import _build_provider_picker_rows
from hermes_cli.runtime_provider import resolve_runtime_provider


def test_empty_profile_offers_openrouter_then_ollama_without_contacting_nous(monkeypatch):
    calls = []
    monkeypatch.setattr(model_catalog, "_fetch_manifest", lambda *args: calls.append(args))
    cfg = load_config()
    assert not anon_auth.guest_allowed()
    assert not model_catalog.get_catalog(force_refresh=True)
    assert not calls
    quick = setup_quick.first_run_power_rows(cfg)
    full, selected = _build_provider_picker_rows(cfg, "", {}, {})
    assert [key for key, _ in quick[:2]] == [row[0] for row in full[:2]] == ["openrouter", "ollama"]
    assert selected == 0
    assert not {"free", "portal"} & dict(quick).keys()
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-local-test")
    assert auth.resolve_provider() == "openrouter"


def test_first_setup_ollama_sticks_to_loopback_even_with_cloud_keys(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-local-test")
    monkeypatch.setenv("OLLAMA_API_KEY", "cloud-test")
    monkeypatch.setenv("OLLAMA_HOST", "https://ollama.example.org")
    calls = []

    def tags(request, **kwargs):
        calls.append((request.full_url, request.get_header("Authorization")))
        return BytesIO(b'{"models": [{"name":"local-model:7b"}]}')

    monkeypatch.setattr(models, "_urlopen_model_catalog_request", tags)
    monkeypatch.setattr(auth, "_prompt_model_selection", lambda choices, **kwargs: choices[0])
    setup_quick._run_first_time_quick_setup(load_config(), tmp_path, False, "ollama")
    assert calls == [("http://127.0.0.1:11434/api/tags", None)]
    assert load_config()["model"]["default"] == "local-model:7b"
    runtime = resolve_runtime_provider()
    assert runtime["base_url"] == "http://127.0.0.1:11434/v1"
    assert runtime["api_key"] not in {"sk-or-local-test", "cloud-test"}


@pytest.mark.parametrize("installed", [[], ["small:7b", "large:14b"]])
def test_standalone_requires_unambiguous_local_model_before_changing_profile(monkeypatch, installed):
    from hermes_cli import standalone
    from hermes_cli.config import get_config_path, save_config

    save_config({"model": {"provider": "openrouter", "default": "existing"}})
    original = get_config_path().read_bytes()
    monkeypatch.setattr(standalone, "probe_ollama_local_models", lambda url: installed)
    with pytest.raises(SystemExit, match="--model"):
        standalone.configure_host("ollama", None)
    assert get_config_path().read_bytes() == original


def test_ollama_profile_can_be_reconfigured_without_login(monkeypatch):
    from argparse import Namespace

    from hermes_cli import setup, standalone

    standalone.configure_host("ollama", "local:7b")
    monkeypatch.setattr(setup, "is_interactive_stdin", lambda: True)
    monkeypatch.setattr(setup, "get_env_value", lambda name: "")
    calls = []
    monkeypatch.setattr(setup, "_run_quick_setup", lambda config, home: calls.append(config["model"]["default"]))
    monkeypatch.setattr(setup, "offer_agent_import", lambda *args: pytest.fail("unexpected first-run import"))
    setup.run_setup_wizard(Namespace(quick=True))
    assert calls == ["local:7b"]


def test_standalone_setup_configures_local_jobs_without_rewriting_remote_policy(monkeypatch):
    from argparse import ArgumentParser

    from approval.context import _get_cron_approval_mode, _get_single_query_approval_mode, _get_unattended_approval_mode
    from hermes_cli.config import save_config
    from hermes_cli.setup import run_setup_wizard
    from hermes_cli.status import _effective_provider_label
    from hermes_cli.subcommands.setup import build_setup_parser

    save_config({
        "model": {"provider": "nous", "default": "old", "key_env": "OLD_TOKEN"},
        "display": {"language": "fr"},
    })
    parser = ArgumentParser()
    build_setup_parser(parser.add_subparsers(), cmd_setup=run_setup_wizard)
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-local-test")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://previous.example.org/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "previous-key")
    for args, provider, url in [
        ([], "openrouter", "https://openrouter.ai/api/v1"),
        (["ollama", "--model", "local:7b"], "ollama", "http://127.0.0.1:11434/v1"),
    ]:
        parsed = parser.parse_args(["setup", "--standalone", *args])
        parsed.func(parsed)
        cfg = load_config()
        assert cfg["model"]["provider"] == provider
        assert cfg["model"]["default"]
        assert "key_env" not in cfg["model"]
        runtime = resolve_runtime_provider()
        assert runtime["base_url"] == url
        assert runtime["api_key"] != "previous-key"
        assert provider in _effective_provider_label().lower()
        assert cfg["display"]["language"] == "fr"
        assert cfg["terminal"]["backend"] == "local"
        assert cfg["gateway"]["multiplex_profiles"] is False
        assert not cfg["tools"]["connectors"]["enabled"]
        assert not cfg["updates"]["check"]
        assert not cfg["security"]["allow_lazy_installs"]
        assert not cfg["telemetry"]["shared_metrics"]["send"]
        assert _get_cron_approval_mode() == _get_single_query_approval_mode() == "approve"
        assert _get_unattended_approval_mode() == "deny"


def test_saved_hosted_credentials_cannot_restore_removed_services(monkeypatch):
    from hermes_cli.config import save_config
    from hermes_cli.observability.shared_metrics_send_config import resolve_send_config
    from tools.managed_tool_gateway import read_nous_access_token, resolve_free_search_gateway

    cfg = load_config()
    cfg["nous"] = {"guest": True}
    cfg["telemetry"] = {"shared_metrics": {"enabled": True, "send": True}}
    cfg["model_catalog"] = {"enabled": True, "url": "https://hermes-assets.nousresearch.com/api/model-catalog.json"}
    save_config(cfg)
    monkeypatch.setenv("TOOL_GATEWAY_USER_TOKEN", "legacy-token")
    monkeypatch.setenv("NOUS_API_KEY", "legacy-key")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-local-test")
    assert auth.resolve_provider() == "openrouter"
    assert not anon_auth.guest_allowed()
    assert not resolve_send_config(load_config()).send
    assert read_nous_access_token() is None
    assert resolve_free_search_gateway() is None
    monkeypatch.setattr(model_catalog, "_fetch_manifest", lambda *a: pytest.fail("unexpected remote catalog"))
    assert not model_catalog.get_catalog(force_refresh=True)
    for name in ("nous", "nous-api", "nous-portal"):
        assert name not in auth.PROVIDER_REGISTRY
        with pytest.raises(auth.AuthError, match="retired"):
            resolve_runtime_provider(requested=name)


def test_standalone_api_has_no_hosted_enrollment_or_uploads():
    from hermes_cli import web_server
    from hermes_cli.proxy.adapters import ADAPTERS
    from hermes_cli.web_routers.oauth import _build_oauth_catalog

    paths = web_server.app.openapi()["paths"]
    assert "/api/status" in paths
    assert not any(path.startswith(("/api/cloud/", "/api/portal", "/api/providers/oauth/nous/",
                                    "/api/ops/debug-share")) for path in paths)
    assert "nous" not in {provider["id"] for provider in _build_oauth_catalog()}
    assert "xai" in ADAPTERS and "nous" not in ADAPTERS
    assert "/api/shared-metrics/consent" not in paths


def test_tool_setup_has_no_subscription_rows():
    from hermes_cli.tools_config import TOOL_CATEGORIES
    from hermes_cli.tools_config_providers import _visible_providers

    rows = [row for cat in TOOL_CATEGORIES.values() for row in _visible_providers(cat, {})]
    assert any(row.get("tts_provider") == "edge" for row in rows)
    assert not any(row.get("requires_nous_auth") or row.get("managed_nous_feature") for row in rows)
