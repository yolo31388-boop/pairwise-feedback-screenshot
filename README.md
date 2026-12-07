# pairwise-feedback-screenshot

## 领域

应用开发

## 主题

应用内反馈与截图

## 说明

截图按窗口、提交按单号、重复按指纹。

## 目录

- `desktop/__init__.py`
- `desktop/feedback.py`：15 个待实现函数，当前全部抛出 `NotImplementedError`
- `tests/test_feedback.py`：15 个参数化用例
- `conftest.py`：把仓库根目录加入 `sys.path`

## 运行

```bash
python -m pytest -q
```

初始状态：15 个用例全部失败。
