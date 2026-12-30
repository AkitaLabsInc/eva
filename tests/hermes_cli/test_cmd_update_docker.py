"""Docker installations require an Eva image rebuild on the host."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from hermes_cli.main import cmd_update

# ---------- cmd_update (apply path) ----------

@patch("hermes_cli.config.is_managed", return_value=False)
@patch("hermes_cli.config.detect_install_method", return_value="docker")
@patch("hermes_cli.version_info.get_version_info")
@patch("subprocess.run")
def test_cmd_update_in_docker_prints_guidance_and_exits(
    mock_run, _mock_version, _mock_method, _mock_managed, capsys
):
    """``eva update`` inside Docker → friendly message + exit 2, no git calls.

    Exit 2 = refused-by-contract (#91277 Phase 3), distinct from exit-1 errors.
    """
    with pytest.raises(SystemExit) as excinfo:
        cmd_update(SimpleNamespace(check=False))

    assert excinfo.value.code == 2
    out = capsys.readouterr().out
    assert "doesn't apply inside the Docker container" in out
    assert "docker build -t eva:local https://github.com/sh4un-dot-com/hermes-agent.git#main" in out

    # No git invocations — the early-return must beat every git command.
    git_calls = [c for c in mock_run.call_args_list if c.args and c.args[0] and "git" in str(c.args[0][0])]
    assert git_calls == [], f"expected no git calls, got: {git_calls}"
