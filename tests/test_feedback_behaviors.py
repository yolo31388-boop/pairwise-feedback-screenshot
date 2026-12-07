"""反馈与截图六项修复的行为回归测试（在 15 个契约用例之外）。"""

from __future__ import annotations

import json

import pytest

import desktop.feedback as fbk


ENTRIES = [
    "fbk_window_capture", "fbk_ticket_number", "fbk_log_excerpt",
    "fbk_draft_save", "fbk_fingerprint_merge", "fbk_status_query",
    "load_feedback", "build_feedback", "render_feedback", "validate_feedback",
    "metrics_feedback", "audit_feedback", "fallback_feedback",
    "determinism_feedback", "replay_feedback",
]


@pytest.fixture(autouse=True)
def _isolate():
    fbk.reset_worlds()
    yield
    fbk.reset_worlds()


# --- 0. 契约 ----------------------------------------------------------------


@pytest.mark.parametrize("name", ENTRIES)
def test_entries_return_json_friendly_ok_dict(name):
    result = getattr(fbk, name)(1)
    assert isinstance(result, dict)
    assert result.get("ok") is True
    json.dumps(result, ensure_ascii=False, default=str)


@pytest.mark.parametrize("name", ENTRIES)
@pytest.mark.parametrize("args", [(), (None,), ("garbage",), (object(),), ([1, 2],),
                                  ({"x": object()},), (True,), (0,), (3.5,)])
def test_entries_tolerate_junk(name, args):
    result = getattr(fbk, name)(*args)
    assert isinstance(result, dict) and result.get("ok") is True


# --- 1. 截图按窗口 ----------------------------------------------------------


def test_capture_uses_window_client_area_not_desktop():
    r = fbk.fbk_window_capture(1)
    assert r["checks"]["captures_window_only"]
    assert r["capture"]["pixels"]["region"] == "window"
    assert r["capture"]["rect"] == {"x": 240, "y": 156, "width": 1280, "height": 684}
    # 旧实现整屏截图，隐私面积被排除
    assert r["legacy"]["rect"]["width"] == 1920
    assert r["excluded_pixels"] > 0


def test_capture_clips_window_beyond_screen():
    screen = {"width": 1920, "height": 1080}
    window = {"id": "w", "client_area": {"x": 1800, "y": 1000, "width": 600, "height": 400}}
    capture = fbk.capture_window(screen, window)
    assert capture.clipped is True
    assert capture.rect == {"x": 1800, "y": 1000, "width": 120, "height": 80}
    assert capture.pixels["region"] == "window"


# --- 2. 提交按单号 ----------------------------------------------------------


def test_ticket_is_stable_checksummed_and_tamper_proof():
    r = fbk.fbk_ticket_number(1)
    assert r["same_input_same_ticket"] is True
    assert r["verified"] is True
    assert fbk.verify_ticket_number(r["ticket"])
    assert not fbk.verify_ticket_number(r["tampered_example"])
    assert r["legacy"]["ticket"] is None


def test_different_issue_gets_different_ticket():
    a = fbk.build_ticket_number({"title": "A", "body": "导出空白"})
    b = fbk.build_ticket_number({"title": "B", "body": "导出空白"})
    assert a != b
    assert fbk.verify_ticket_number(a) and fbk.verify_ticket_number(b)


# --- 3. 日志按片段截取 ------------------------------------------------------


def test_log_excerpt_respects_line_and_byte_budget():
    log = {"lines": [f"line {i} " + "x" * 40 for i in range(400)]}
    excerpt = fbk.excerpt_log(log, around="line 200", line_budget=40, byte_budget=200)
    assert excerpt["selected_lines"] <= 40
    assert excerpt["excerpt_bytes"] <= 200
    assert excerpt["upload_size_ok"] is True
    assert excerpt["truncated"] is True
    assert excerpt["omitted_head"] > 0 and excerpt["omitted_tail"] > 0


def test_single_huge_line_is_hard_truncated_within_budget():
    excerpt = fbk.excerpt_log({"lines": ["Y" * 50_000]}, byte_budget=1024)
    assert excerpt["excerpt_bytes"] <= 1024
    assert excerpt["upload_size_ok"] is True


def test_log_excerpt_keeps_context_around_anchor():
    lines = [f"noise {i}" for i in range(100)]
    lines[60] = "ERROR: 导出失败 trace id=abc"
    excerpt = fbk.excerpt_log({"lines": lines}, around="ERROR:")
    assert excerpt["line_range"][0] <= 60 < excerpt["line_range"][1]
    assert "ERROR:" in excerpt["text"]


# --- 4. 草稿按本地保存 ------------------------------------------------------


def test_draft_survives_page_switch(tmp_path):
    storage = fbk.FileDraftStorage(tmp_path)
    world = fbk.make_world(storage=storage)
    r = fbk.fbk_draft_save(world)
    assert r["restored"] and r["after"] == r["before"]
    assert r["chars_preserved"] and r["checks"]["key_scoped"]


def test_corrupt_draft_file_is_quarantined(tmp_path):
    storage = fbk.FileDraftStorage(tmp_path)
    storage._path("u:feedback.form").write_text("{broken", encoding="utf-8")
    assert storage.load("u:feedback.form") is None
    assert storage.quarantined and tmp_path.exists()


def test_never_saved_draft_is_absent(tmp_path):
    storage = fbk.FileDraftStorage(tmp_path)
    assert storage.load("nobody:feedback.form") is None


# --- 5. 重复按指纹合并 ------------------------------------------------------


def test_three_duplicate_submissions_merge_to_one_ticket():
    r = fbk.fbk_fingerprint_merge(1)
    assert r["unique_tickets"] == 1
    assert r["merged_into_same_ticket"] is True
    assert all(rep["merged"] for rep in r["repeats"])
    assert r["checks"]["duplicate_count_visible"] is True


def test_fingerprint_ignores_whitespace_and_punctuation():
    base = {"title": "导出空白", "body": "PDF 打开是空白"}
    noisy = {"title": " 导出空白！", "body": "PDF打开是空白。"}
    assert fbk.issue_fingerprint(base) == fbk.issue_fingerprint(noisy)


def test_different_issue_not_merged():
    registry = fbk.TicketRegistry()
    a = registry.submit({"title": "导出空白", "body": "PDF"})
    b = registry.submit({"title": "登录闪退", "body": "点击登录就退出"})
    assert a["ticket"] != b["ticket"]
    assert len(registry.by_number) == 2


# --- 6. 状态按可查询 --------------------------------------------------------


def test_status_can_be_queried_by_ticket_number():
    r = fbk.fbk_status_query(1)
    assert r["query"]["found"] is True
    assert r["status"] == "fixed"
    assert len(r["history"]) >= 2
    assert r["unknown"]["found"] is False


def test_registry_status_advances_and_is_visible():
    registry = fbk.TicketRegistry()
    submitted = registry.submit({"title": "T", "body": "B"})
    registry.advance(submitted["ticket"], "in_progress")
    found = registry.query(submitted["ticket"])
    assert found["found"] and found["ticket"]["status"] == "in_progress"


# --- 基础设施 ---------------------------------------------------------------


def test_build_wires_all_six_fixes():
    r = fbk.build_feedback(1)
    assert r["all_requirements_met"]
    assert r["submission"]["capture"]["pixels"]["region"] == "window"
    assert fbk.verify_ticket_number(r["submission"]["ticket"])


def test_validate_rejects_broken_config():
    bad = {
        "app_window": {"client_area": {"x": 1500, "y": 100, "width": 600, "height": 600}},
    }
    # 窗口大部分在屏幕外：截图会被裁掉，配置不合法 -> 拒绝
    result = fbk.validate_feedback(bad)
    assert result["valid"] is False
    assert result["problems"]


def test_audit_monotonic_and_all_stages():
    r = fbk.audit_feedback(1)
    assert r["monotonic"] and r["all_stages_ran"]
    seqs = [e["seq"] for e in r["events"]]
    assert seqs == list(range(1, len(seqs) + 1))


def test_fallback_all_safe():
    r = fbk.fallback_feedback(1)
    assert r["all_safe"]
    assert r["cases"]["window_offscreen"]["safe"]
    assert r["cases"]["corrupt_draft"]["safe"]


def test_determinism_and_replay_stable():
    det = fbk.determinism_feedback(1)
    rep = fbk.replay_feedback(1)
    assert det["deterministic"] and rep["stable"]
    assert rep["all_covered"] and rep["checks"]["frame_count"]
