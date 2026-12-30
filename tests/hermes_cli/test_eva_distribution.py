"""Eva's release snapshot is the source for bundled integrations."""

import pytest

from hermes_cli import plugin_catalog, telegram_managed_bot, tools_config_providers
from hermes_cli.plugins_provenance import Provenance, ProvenanceClass
from hermes_cli.plugins_updates import check_provenanced


def test_catalog_excludes_retired_publishers_and_keeps_community_pins(tmp_path):
    for name, owner in (("old", "NousResearch"), ("current", "example")):
        (tmp_path / f"{name}.yaml").write_text(
            f"name: {name}\nrepo: https://github.com/{owner}/{name}\nsha: {'a' * 40}\ndefault: true\n",
            encoding="utf-8",
        )
    assert [e.name for e in plugin_catalog.load_catalog(tmp_path)] == ["current"]


@pytest.mark.parametrize("key, value", [
    ("source", "git@github.com:NousResearch/example.git"),
    ("update_url", "https://hermes-assets.nousresearch.com/example/latest.yml"),
])
def test_existing_plugin_pins_do_not_phone_home(tmp_path, key, value):
    record = Provenance("old", ProvenanceClass.GIT, tmp_path, row={key: value})

    def unexpected(url):
        pytest.fail(f"unexpected network request to {url}")

    result = check_provenanced(record, fetch=unexpected, ls_remote=unexpected)
    assert result.reason and "retained" in result.reason
    assert not result.update_available


def test_telegram_defaults_to_manual_pairing(monkeypatch):
    monkeypatch.delenv(telegram_managed_bot.TELEGRAM_ONBOARDING_URL_ENV, raising=False)
    monkeypatch.setattr(telegram_managed_bot.httpx, "post", lambda *_a, **_kw: pytest.fail("no pairing service"))
    assert telegram_managed_bot.create_pairing() is None


def test_provider_menu_keeps_direct_plugins_and_excludes_managed_routes(monkeypatch):
    direct = {"name": "OpenRouter", "imagegen_backend": "openrouter"}
    managed = {"name": "Legacy", "managed_nous_feature": "image_gen"}
    catalog = {"name": "Image Generation", "providers": [{"requires_nous_auth": True}]}
    monkeypatch.setitem(tools_config_providers._PLUGIN_ROW_BUILDERS, catalog["name"], lambda: [managed, direct])
    assert tools_config_providers._visible_providers(catalog, {}) == [direct]
