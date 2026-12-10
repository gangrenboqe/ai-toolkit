# AI Toolkit — 三个能力件，一个仓

> **一句话**：三个工具回答同一类问题：**怎么证明一个 AI 功能真的能用，而不是「跑起来看着像」。**

本仓由三个原仓合并而来（2026-12-10）：它们解决的是同一类问题，只是作用在不同环节。
合并不是为了好看，是为了让人点进这个仓之后，**能在一处看到"证明"这件事的三种做法**。

| 子目录 | 原仓 | 它证明什么 | 关键数字 |
|---|---|---|---|
| [`ai-capability-kit/`](ai-capability-kit/) | ai-capability-kit | AI 功能能不能被客观判对 | agent-tool-loop 选型 20 例 / local-retrieval 召回 / prompt-eval 对比 |
| [`ai-daily-collector/`](ai-daily-collector/) | ai-daily-collector | 自动化能不能不靠人盯着跑 | 16 项测试，CI 故意不联网 |
| [`delivery-observability-tools/`](delivery-observability-tools/) | delivery-observability-tools | 交出去之前能不能先证明它能被验证 | model-call-report / log-triage / windows-inspector |

每个子目录保留自己完整的 README、示例输出与数据，**从子目录 README 进**。

---

## 怎么跑

```bash
# ai-capability-kit 的三个工具
cd ai-capability-kit
python -m unittest discover -s agent-tool-loop/tests -t .
python local-retrieval/demo.py
python prompt-eval/run.py --compare

# ai-daily-collector（测试不联网）
cd ai-daily-collector
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v

# delivery-observability-tools
cd delivery-observability-tools
python -m unittest discover -s model-call-report/tests
python -m unittest discover -s log-triage/tests
pwsh ./windows-inspector/Test-Inspect.ps1
```

**依赖**：Python 标准库为主；`ai-daily-collector` 需 `pip install -r requirements.txt`（见该子目录）。

## CI

每次 push / PR 自动跑三套测试（Windows + Ubuntu × Python 3.11/3.13）。
CI 里写的项数不是作者自述——**每次都由机器重跑**。

## 合并说明

- 合并前三个仓的 CI 各自独立，合并后统一到 `.github/workflows/tests.yml`，用 `working-directory` 指进子目录，**命令原文不动**（改相对路径会踩 unittest 的 top-level dir 推断坑）。
- 三个子目录的 `.github/` 已移除，避免两套 CI 并存。
- 旧仓保留为归档指针，不删除。

## ⭐ 以后加更多内容怎么办（可扩展设计）

**加新子项目不用改 CI。** 子项目列表不是写死在 workflow 里的，而是由
[`scripts/discover_projects.py`](scripts/discover_projects.py) 扫描仓内目录自动得出。

**唯一约定**（目录即注册）：

| 情况 | 判定 | CI 做什么 |
|---|---|---|
| 某目录下有 `tests/test_*.py` | Python 子项目 | 跑 `python -m unittest discover -s tests -t .` |
| 二级目录各自带 `tests/` | 拆成多个子项目 | 每个都单独跑 |
| 某目录里有 `Test-*.ps1` | PowerShell 自测 | 跑 `pwsh ./<路径>` |

**加东西的步骤只有三步**：
1. 把新项目放进仓根的一个目录（或某个已有子项目下的二级目录）
2. 它自带 `tests/test_*.py`
3. 推上去 —— **CI 自动带上它**

想确认会被识别成什么，跑一下就知道：

```bash
python scripts/discover_projects.py
```

**为什么这么设计**：仓库合并以后内容只会越来越多（子项目、文档、数据、示例）。
如果 CI 的子项目列表是写死的，每加一个项目就要改一次 workflow —— 改多了必然漏，
漏了就是"README 说测过了、CI 其实没跑"。**让目录结构本身成为注册表**，就不会漏。

## 许可

PolyForm Noncommercial License 1.0.0 —— 可读、可跑、可学，**不得用于商业目的**。
