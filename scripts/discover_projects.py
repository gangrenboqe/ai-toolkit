"""扫描 ai-toolkit 下的子项目，输出 CI 矩阵。

用途：让「以后加更多子项目」不需要改 workflow —— 加目录即可，CI 自动带上。

约定（唯一）：
  仓根下每个一级目录 = 一个子项目，子项目里满足任一条件即视为「有测试」：
    - 该目录下有 tests/ 且含 test_*.py            -> python 类
    - 该目录下的二级目录各有 tests/ 与 test_*.py  -> 各自算 python 类
    - 目录里有 Test-*.ps1                        -> powershell 类

输出**两个矩阵**（python / powershell）而不是混在一起：
  两者运行环境不同 —— pwsh 在 ubuntu-latest 上不存在，混进同一个矩阵必然报 exit 64。
  （这是实测踩过的坑：CI 第一次跑时 14 个 job 只有 PowerShell 那个红了。）

用法：python scripts/discover_projects.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # ai-toolkit/


def discover() -> dict:
    py: list[dict] = []
    ps: list[dict] = []
    for sub in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        if sub.name.startswith(".") or sub.name in {"dot_state", "node_modules"}:
            continue

        # 1) 该目录本身就是 python 子项目
        if (sub / "tests").is_dir() and any((sub / "tests").glob("test_*.py")):
            py.append({"dir": sub.name, "kind": "python",
                       "cmd": "python -m unittest discover -s tests"})

        # 2) 该目录下的二级目录各自是 python 子项目
        for inner in sorted(p for p in sub.iterdir() if p.is_dir()):
            if (inner / "tests").is_dir() and any((inner / "tests").glob("test_*.py")):
                py.append({"dir": f"{sub.name}/{inner.name}", "kind": "python",
                           "cmd": "python -m unittest discover -s tests"})

        # 3) PowerShell 自测（单独一类，只跑在 windows-latest）
        for script in sorted(sub.rglob("Test-*.ps1")):
            rel = script.relative_to(ROOT).as_posix()
            ps.append({"dir": sub.name, "kind": "powershell",
                       "cmd": f"pwsh ./{rel}"})
    return {"python": py, "powershell": ps}


if __name__ == "__main__":
    print(json.dumps(discover(), ensure_ascii=False, indent=2))
