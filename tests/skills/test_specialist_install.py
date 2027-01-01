"""Fresh installs and upgrades across a built-in to official skill move."""

import json

from tools import skills_sync
from tools.skills_hub_official import OptionalSkillSource


def test_fresh_profile_can_add_specialist_skills_on_demand(tmp_path, monkeypatch):
    root = tmp_path / "skills"
    monkeypatch.setattr(skills_sync, "SKILLS_DIR", root)
    skills_sync.sync_skills(quiet=True)
    assert (root / "research/market-desk/SKILL.md").is_file()
    assert not (root / "research/options-lab").exists()
    bundle = OptionalSkillSource().fetch("official/research/options-lab")
    assert bundle is not None
    assert bundle.identifier == "official/research/options-lab"
    assert "SKILL.md" in bundle.files


def test_upgrade_keeps_old_copies_and_only_adopts_unedited_skills(tmp_path, monkeypatch):
    root = tmp_path / "skills"
    monkeypatch.setattr(skills_sync, "SKILLS_DIR", root)
    # Seed a previous release from a separate tree to also exercise the old manifest.
    previous = tmp_path / "previous"
    optional = tmp_path / "optional"
    for name in ("editor", "producer", "reviewer"):
        dest = previous / "media" / name
        dest.mkdir(parents=True)
        (dest / "SKILL.md").write_text(f"---\nname: {name}\n---\nOriginal\n", encoding="utf-8")
    monkeypatch.setenv("HERMES_BUNDLED_SKILLS", str(previous))
    monkeypatch.setenv("HERMES_OPTIONAL_SKILLS", str(optional))
    skills_sync.sync_skills(quiet=True)
    custom = root / "media/producer/SKILL.md"
    custom.write_text("---\nname: producer\n---\nMy workflow\n", encoding="utf-8")
    deleted = root / "media/reviewer/SKILL.md"
    deleted.unlink()
    deleted.parent.rmdir()

    (optional / "media").mkdir(parents=True)
    for name in ("editor", "producer", "reviewer"):
        (previous / "media" / name).rename(optional / "media" / name)
    result = skills_sync.sync_skills(quiet=True)
    assert result["optional_provenance_backfilled"] == ["editor"]
    assert (root / "media/editor/SKILL.md").read_bytes() == (optional / "media/editor/SKILL.md").read_bytes()
    assert "My workflow" in custom.read_text(encoding="utf-8")
    assert not deleted.exists()
    installed = json.loads((root / ".hub/lock.json").read_text(encoding="utf-8"))["installed"]
    assert set(installed) == {"editor"}
    assert installed["editor"]["identifier"] == "official/media/editor"
    assert not skills_sync.sync_skills(quiet=True)["optional_provenance_backfilled"]
