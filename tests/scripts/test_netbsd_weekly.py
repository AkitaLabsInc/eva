"""The appliance review belongs to the active profile, with no autonomous tool access."""
import pytest


@pytest.mark.platforms("posix")
def test_weekly_review_preserves_existing_jobs_and_is_idempotent(tmp_path, monkeypatch):
    from cron.jobs import create_job, list_jobs
    from scripts.netbsd_weekly import install

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    before = create_job("Existing job", "every 2h")
    first = install()
    assert install()["id"] == first["id"]
    jobs = list_jobs()
    assert {job["id"] for job in jobs} == {before["id"], first["id"]}
    assert first["timezone"] == "America/Toronto" and first["enabled_toolsets"] == []
    assert first["deliver"] == "inbox" and not first["no_agent"]
    assert first["schedule"]["expr"] == "0 9 * * 1"
    script = tmp_path / "scripts" / first["script"]
    script.write_text("a local edit")
    with pytest.raises(FileExistsError):
        install()
    assert script.read_text() == "a local edit"
