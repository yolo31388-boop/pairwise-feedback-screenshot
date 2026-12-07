# pairwise-feedback-screenshot

## 领域

应用开发

## 主题

应用内反馈与截图

## 说明

截图按窗口、提交按单号、重复按指纹。

## 目录

- `desktop/__init__.py`
- `desktop/feedback.py`：反馈/截图引擎，15 个入口（六个修复 + 九个生命周期）
- `tests/test_feedback.py`：仓库自带 15 个参数化契约用例（原样保留）
- `tests/test_feedback_behaviors.py`：六项修复 + 基础设施的行为回归
- `verify_behaviors.py`：不依赖 pytest 的独立自检（可直接 `python3 -I` 运行）
- `conftest.py`：把仓库根目录加入 `sys.path`

## 运行

```bash
python -m pytest -q
# 预期：185 passed（15 个原契约 + 170 个行为断言）

python3 -I verify_behaviors.py
# 预期末行：ALL PASS
```

## 六个修复与函数对应

| 线上缺陷（简报场景） | 修复手段 | 入口 / 引擎函数 |
| --- | --- | --- |
| 点反馈截图带上整个桌面，泄露其他窗口隐私 | 截图按应用窗口：只截客户区，越界按屏幕裁切，超上限降采样 | `fbk_window_capture` / `capture_window`、`_window_rect`、`_intersect` |
| 提交后没有单号，用户无法查询进度 | 提交按单号返回：`FB-YYYYMMDD-<8位指纹>-<校验位>`，同内容同号，篡改可检出 | `fbk_ticket_number` / `build_ticket_number`、`verify_ticket_number` |
| 上传日志整文件超限失败 | 日志按片段截取：以问题行为锚点，行数/字节双预算，首尾省略标记 | `fbk_log_excerpt` / `excerpt_log` |
| 填写内容切换页面后丢失 | 草稿按本地保存：以用户+页面为键，原子写 JSON，损坏文件隔离 | `fbk_draft_save` / `Draft`、`FileDraftStorage`、`draft_key` |
| 同一问题重复提交三次出现三条工单 | 重复按指纹合并：问题文本规范化后算指纹，同指纹累加重复计数 | `fbk_fingerprint_merge` / `issue_fingerprint`、`TicketRegistry` |
| 状态不可查询 | 状态按可查询：按单号返回状态与事件时间线，未知单号结构化未命中 | `fbk_status_query` / `TicketRegistry.query`、`advance` |

九个生命周期入口复用同一套原语：`load_feedback`（配置加载与 schema）、
`build_feedback`（串起六项修复的提交包）、`render_feedback`（纯数据视图）、
`validate_feedback`（窗口/屏幕/单号/日志预算校验，`strict` 抛结构化错误）、
`metrics_feedback`（六项指标汇总）、`audit_feedback`（追加式事件审计）、
`fallback_feedback`（窗口越界、草稿损坏、空/超长日志、非法单号四类降级）、
`determinism_feedback`（三次独立运行签名一致）、`replay_feedback`（六步事件轨迹回放）。

调用约定：所有入口接受统一契约 `fn(1)`，返回内置确定性场景的 `ok=True`
富字典（含 `checks` / `all_requirements_met`）；也接受配置字典 /
`FeedbackWorld` 的有状态调用。空参、`None`、字符串、对象、列表、畸形字典
等垃圾输入都返回结构化字典而不抛异常。模块只依赖标准库，输出可 JSON 序列化。

