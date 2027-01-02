"""Repeated compression must preserve new user words even after an earlier handoff."""

from agent.context_compressor import ContextCompressor


def _compressor():
    c = ContextCompressor(model="test/model", config_context_length=100_000, quiet_mode=True)
    c._session_id = "continuity"
    return c


def test_fallback_after_an_earlier_compaction_keeps_the_correction_and_current_lookup():
    c = _compressor()
    c._previous_summary = c._augment_summary_lean(
        "First plan", [{"role": "user", "content": "Book the north hall."}])
    turns = [
        {"role": "user", "content": "The venue changed to the atrium."},
        {"role": "assistant", "content": "I'll check the booking."},
        {"role": "user", "content": "Use the same time."},
    ]
    summary = c._build_static_fallback_summary(turns)
    assert "north hall" in summary
    assert "> The venue changed to the atrium." in summary
    assert "> Use the same time." in summary
    assert "The 3 compacted message(s)" in summary


def test_summary_echo_cannot_suppress_new_quotes_or_include_synthetic_user_rows():
    c = _compressor()
    previous = c._augment_summary_lean("Notes", [{"role": "user", "content": "First draft."}])
    turns = [
        {"role": "user", "content": "[System: task scheduler finished]"},
        {"role": "user", "content": "Please leave the charts in."},
    ]
    summary = c._augment_summary_lean(previous, turns)
    assert "> Please leave the charts in." in summary
    assert "task scheduler finished" not in summary
    assert c._augment_summary_lean(summary, turns) == summary
