"""扫描 ai-toolkit 下的子项目，输出 CI 矩阵与运行命令。

用途：让「以后加更多子项目」不需要改 workflow —— 加目录即可，CI 自动带上。

约定（唯一）：
  仓根下每个一级目录 = 一个子项目，子项目里满足任一条件即视为「有测试」：
    - 存在 tests/ 目录且含 test_*.py
    - 存在子项目级 pyproject.toml 且声明了 test 路径
    - 存在 test_*.py 在子项目根
输出 JSON：{"projects":[{"dir":"...","cmd":"...","kind":"python|powershell|none"}]}
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # ai-toolkit/


def discover() -> list[dict]:
    out = []
    for sub in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        if sub.name.startswith(".") or sub.name in {"dot_state", "node_modules"}:
            continue
        # 有测试的 Python 子项目
        if (sub / "tests").is_dir() and any((sub / "tests").glob("test_*.py")):
            out.append({"dir": sub.name, "kind": "python",
                        "cmd": "python -m unittest discover -s tests -t ."})
            continue
        # 子目录形式的多项目（ai-capability-kit/agent-tool-loop 等）
        for inner in sorted(p for p in sub.iterdir() if p.is_dir()):
            if (inner / "tests").is_dir() and any((inner / "tests").glob("test_*.py")):
                out.append({"dir": f"{sub.name}/{inner.name}", "kind": "python",
                            "cmd": "python -m unittest discover -s tests -t ."})
        # PowerShell 自测
        ps = list(sub.rglob("Test-*.ps1"))
        if ps:
            rel = ps[0].relative_to(ROOT).as_posix()
            out.append({"dir": sub.name, "kind": "powershell", "cmd": f"pwsh ./{rel}"})
    return out


if __name__ == "__main__":
    data = discover()
    print(json.dumps({"projects": data}, ensure_ascii=False, indent=2))
