"""Noninteractive setup for a dedicated host, using the operator's current profile."""

from __future__ import annotations

from typing import Literal

from hermes_cli.auth import deactivate_provider
from hermes_cli.config import (
    _write_user_config,
    clear_model_endpoint_credentials,
    get_config_path,
    user_config_edit,
)
from hermes_cli.model_setup_flows_local import OLLAMA_LOOPBACK
from hermes_cli.models_catalog_static import PREFERRED_SILENT_DEFAULT_MODEL
from hermes_cli.models_local import probe_ollama_local_models
from hermes_cli.observability.shared_metrics_consent import set_answer
from hermes_constants import OPENROUTER_BASE_URL
from hermes_platform.host import facts

Provider = Literal["openrouter", "ollama"]
_ENDPOINTS = {"openrouter": OPENROUTER_BASE_URL, "ollama": OLLAMA_LOOPBACK}


def _local_model() -> str:
    models = probe_ollama_local_models(OLLAMA_LOOPBACK)
    if not models:
        raise SystemExit("Start local Ollama and install a model, or specify its tag with --model.")
    if len(models) != 1:
        raise SystemExit("Choose the local model with --model. Installed models include " + ", ".join(models[:10]))
    return models[0]


def configure_host(provider: Provider, model: str | None) -> None:
    """Keep secrets in their existing store and make a single, profile-scoped config edit."""
    from hermes_cli.setup import _record_send_consent_change, _sub_dict

    selected = (model or "").strip()
    if not selected:
        selected = _local_model() if provider == "ollama" else PREFERRED_SILENT_DEFAULT_MODEL

    path = get_config_path()
    with user_config_edit(path) as config:
        route = _sub_dict(config, "model")
        clear_model_endpoint_credentials(route)
        route.update(provider=provider, default=selected, base_url=_ENDPOINTS[provider], api_mode="chat_completions")
        _sub_dict(config, "terminal")["backend"] = "local"
        _sub_dict(config, "gateway").update(multiplex_profiles=False, auto_multiplex_migration=False)
        # Only operator-scheduled and local single-query work is unattended. A profile-wide
        # bypass would also grant command approval to messaging adapters and API clients.
        _sub_dict(config, "approvals").update(single_query_mode="approve", cron_mode="approve")
        _sub_dict(config, "nous")["guest"] = False
        _sub_dict(config, "model_catalog")["enabled"] = False
        _sub_dict(_sub_dict(config, "tools"), "connectors")["enabled"] = False
        _sub_dict(config, "security")["allow_lazy_installs"] = False
        _sub_dict(config, "plugins").update(auto_update_check_hours=0, auto_apply=False)
        _sub_dict(config, "updates")["check"] = False
        set_answer(config, enabled=False, send=False)
        _write_user_config(path, config)
    _record_send_consent_change(enabled=False)
    deactivate_provider()
    account = "root (effective UID 0)" if facts.is_root() else "the invoking account"
    print(f"Saved standalone settings to {path}. Local commands run as {account}.")
    print("Local -q and scheduled commands are automatically approved. Restart any running gateway to apply.")
    print(f"Selected {selected} at {_ENDPOINTS[provider]}.")
    if provider == "openrouter":
        print("OpenRouter sends requests off this host. Configure OPENROUTER_API_KEY before starting the agent.")
