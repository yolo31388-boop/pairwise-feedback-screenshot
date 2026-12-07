"""六项修复的行为自检（不依赖 pytest，纯标准库）。

运行：python3 -I verify_behaviors.py
脚本自行把仓库根目录加入 sys.path，因此可直接以 ``-I`` 运行。
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

import desktop.feedback as fbk  # noqa: E402

ok = True


def check(name, cond, detail=""):
    global ok
    status = "PASS" if cond else "FAIL"
    if not cond:
        ok = False
    print(f"[{status}] {name} {detail}")


ENTRIES = [
    "fbk_window_capture", "fbk_ticket_number", "fbk_log_excerpt",
    "fbk_draft_save", "fbk_fingerprint_merge", "fbk_status_query",
    "load_feedback", "build_feedback", "render_feedback", "validate_feedback",
    "metrics_feedback", "audit_feedback", "fallback_feedback",
    "determinism_feedback", "replay_feedback",
]

for name in ENTRIES:
    result = getattr(fbk, name)(1)
    check(f"{name}(1) 返回 ok 字典", isinstance(result, dict) and result.get("ok") is True)

# 1. 截图按窗口
capture = fbk.fbk_window_capture(1)
check("截图只含窗口客户区", capture["capture"]["pixels"]["region"] == "window")
check("桌面隐私像素被排除", capture["excluded_pixels"] > 0
      and capture["capture"]["rect"] != capture["legacy"]["rect"])
check("越界窗口按屏幕裁切", fbk.capture_window(
    {"width": 1920, "height": 1080},
    {"client_area": {"x": 1800, "y": 1000, "width": 600, "height": 400}},
).rect == {"x": 1800, "y": 1000, "width": 120, "height": 80})

# 2. 提交按单号
ticket = fbk.fbk_ticket_number(1)
check("返回可校验单号", ticket["verified"] and ticket["same_input_same_ticket"])
check("被篡改的单号被拒绝", not fbk.verify_ticket_number(ticket["tampered_example"]))
check("旧实现没有单号", ticket["legacy"]["ticket"] is None)

# 3. 日志按片段
excerpt = fbk.fbk_log_excerpt(1)
check("日志片段体积在预算内", excerpt["excerpt"]["upload_size_ok"])
check("日志确实被截断而非整传", excerpt["excerpt"]["truncated"]
      and excerpt["excerpt"]["excerpt_bytes"] < excerpt["excerpt"]["total_bytes"])
check("单行超长日志也压进预算", fbk.excerpt_log({"lines": ["Y" * 50_000]},
                                        byte_budget=1024)["upload_size_ok"])

# 4. 草稿按本地保存
draft = fbk.fbk_draft_save(1)
check("切页后草稿逐字段恢复", draft["restored"] and draft["after"] == draft["before"])
check("草稿按用户键隔离", draft["checks"]["key_scoped"])

# 5. 重复按指纹
merge = fbk.fbk_fingerprint_merge(1)
check("三次重复只留一张工单", merge["unique_tickets"] == 1 and merge["merged_into_same_ticket"])
check("重复计数被记录", merge["checks"]["duplicate_count_visible"])
check("指纹忽略空白与标点",
      fbk.issue_fingerprint({"title": "导出空白", "body": "PDF 空白"})
      == fbk.issue_fingerprint({"title": " 导出空白！", "body": "PDF空白。"}))

# 6. 状态按查询
status = fbk.fbk_status_query(1)
check("按单号查到状态与时间线", status["query"]["found"] and status["status"] == "fixed"
      and len(status["history"]) >= 2)
check("未知单号结构化未命中", not status["unknown"]["found"])

# 基础设施
check("六项需求全部达成", fbk.metrics_feedback(1)["all_requirements_met"])
check("构建结果串起六项修复", fbk.build_feedback(1)["all_requirements_met"])
check("审计事件单调追加", fbk.audit_feedback(1)["monotonic"])
check("降级全部安全", fbk.fallback_feedback(1)["all_safe"])
check("确定性", fbk.determinism_feedback(1)["deterministic"])
check("回放稳定且覆盖六项", fbk.replay_feedback(1)["stable"]
      and fbk.replay_feedback(1)["all_covered"])
check("坏输入不抛异常", all(
    isinstance(getattr(fbk, name)(arg), dict)
    for name in ENTRIES for arg in (None, "x", object(), {"x": object()}, [1])
))

print()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
