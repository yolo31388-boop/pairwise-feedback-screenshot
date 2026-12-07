import pytest
import desktop.feedback as mod

CASES = [
    ("fbk_window_capture", (1,)),
    ("fbk_ticket_number", (1,)),
    ("fbk_log_excerpt", (1,)),
    ("fbk_draft_save", (1,)),
    ("fbk_fingerprint_merge", (1,)),
    ("fbk_status_query", (1,)),
    ("load_feedback", (1,)),
    ("build_feedback", (1,)),
    ("render_feedback", (1,)),
    ("validate_feedback", (1,)),
    ("metrics_feedback", (1,)),
    ("audit_feedback", (1,)),
    ("fallback_feedback", (1,)),
    ("determinism_feedback", (1,)),
    ("replay_feedback", (1,)),
]

@pytest.mark.parametrize("fn_name,args", CASES)
def test_contract(fn_name, args):
    fn = getattr(mod, fn_name)
    assert fn(*args) is not None
