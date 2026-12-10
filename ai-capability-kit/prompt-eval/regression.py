"""v4 自动回归入口：跑当前正式版提示词，与基线比对，输出「好 / 持平 / 差」。

用法：
  python regression.py                    # 跑 prompts/v3.md 全部用例，与 baseline.json 比对
  python regression.py --update-baseline  # 显式把本次成绩写为新基线（改基线的唯一方式）

退出码：
  0 = 持平或好于基线
  1 = 差于基线（CI 门禁靠它变红）
  2 = 基线缺失 / 环境错误

🔴 门禁设计（成败关键）：本脚本在比对时**绝不写基线文件**——
基线只能通过 --update-baseline 显式更新。否则每次跑完自动把基线抬上去，
「差于基线就变红」的门禁就失效了。

零第三方依赖：只用 Python 标准库。Python 3.11 / 3.13 均可运行。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import date
from pathlib import Path

from backend import OfflineSimModel
from run import CASES_PATH, DEFAULT_PROMPT, evaluate, load_cases, load_prompt, make_backend

ROOT = Path(__file__).resolve().parent
DEFAULT_BASELINE = ROOT / "baseline.json"
LIVE_BASELINE = ROOT / "baseline_live.json"


def cases_fingerprint() -> str:
    """用例集文件内容指纹：用例增删改都会变。逐用例比较的信任根。"""
    return hashlib.sha256(CASES_PATH.read_bytes()).hexdigest()[:16]


def backend_desc() -> str:
    mode = (os.environ.get("PAI_EVAL_BACKEND") or "offline").strip().lower()
    if mode == "live":
        _, desc = make_backend()
        return desc
    return "OfflineSimModel（离线确定性模拟，非真实 LLM）"


def compare(current: int, baseline: int) -> str:
    """纯函数：本次通过数 vs 基线通过数 → "better" / "same" / "worse"。"""
    if current > baseline:
        return "better"
    if current == baseline:
        return "same"
    return "worse"


def load_baseline(path: Path) -> dict:
    """读基线。缺失 / 不是 JSON / 缺关键字段 → 明确报错，绝不静默新建。"""
    if not path.exists():
        raise FileNotFoundError(
            f"基线文件不存在: {path}\n"
            "基线只能用 `python regression.py --update-baseline` 显式建立，"
            "回归检查不会自动创建（防止基线被悄悄抬走）。"
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    for key in ("passed", "total"):
        if not isinstance(data.get(key), int):
            raise ValueError(f"基线文件缺少整数字段 {key}: {path}")
    return data


def write_baseline(path: Path, summary: dict) -> None:
    """显式更新基线。只有 --update-baseline 会走到这里。

    2026-12-03 升级（复核方 P1 建议）：基线除通过数外，还固化
    逐用例通过状态（per_case）与用例集指纹（cases_fingerprint），
    使门禁能做「总数相同但单条回退」的逐用例比较。
    """
    payload = {
        "passed": summary["passed"],
        "total": summary["total"],
        "per_case": {pc["id"]: pc["passed"] for pc in summary["per_case"]},
        "cases_fingerprint": cases_fingerprint(),
        "backend": backend_desc(),
        "updated": date.today().isoformat(),
        "note": "只能用 python regression.py --update-baseline 显式更新；回归检查绝不写此文件",
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_current() -> dict:
    """跑当前正式版（prompts/v3.md）全部用例，返回汇总。

    PAI_EVAL_BACKEND=offline（默认）→ 离线确定性；=live → 真实模型（花真金白银）。
    live 模式基线默认写/读 baseline_live.json，与离线基线互不干扰。
    """
    mode = (os.environ.get("PAI_EVAL_BACKEND") or "offline").strip().lower()
    cases = load_cases(CASES_PATH)
    if mode == "live":
        quick = os.environ.get("PAI_EVAL_QUICK")
        if quick:
            cases = cases[: max(1, int(quick))]
    system = load_prompt(DEFAULT_PROMPT)
    backend, _ = make_backend()
    return evaluate(system, cases, backend)


def render_verdict(current: dict, baseline: dict, cases: list[dict]) -> tuple[str, str]:
    """返回 (结论文本, 退出码)。

    基线带 per_case（2026-12-03 起的标准格式）→ **逐用例比较**：
    任何「基线通过→现在失败」都算差于基线，**即使总数相同**
    （复核方指出的漏洞：A 挂 B 过、总数不变，旧门禁显示持平）。
    旧格式基线（仅通过数）→ 回退为计数比较并提示重建。
    """
    current_n, baseline_n = current["passed"], baseline["passed"]
    head = (
        f"本次成绩：{current_n}/{current['total']}\n"
        f"基线成绩：{baseline_n}/{baseline.get('total', '?')}（{baseline.get('updated', '未知日期')} 更新）\n"
    )
    base_map = baseline.get("per_case")
    if not isinstance(base_map, dict):
        verdict = compare(current_n, baseline_n)
        tail = {
            "same": "与基线比对：**持平** ✅",
            "better": "与基线比对：**好于基线** 📈\n注意：基线不会自动上涨。确认后用 --update-baseline 显式更新。",
            "worse": (f"与基线比对：**差于基线** ❌（少通过 {baseline_n - current_n} 条）\n"
                      f"未通过的用例：{_failed_detail(current)}\n"
                      "处理：先弄清变差的原因，修回来，或经人工确认后 --update-baseline 接受新基线。"),
        }[verdict]
        hint = "\n⚠️ 基线为旧格式（仅通过数），无法逐用例比较。建议：python regression.py --update-baseline 重建。"
        return head + tail + hint, ("1" if verdict == "worse" else "0")

    cur_map = {pc["id"]: pc for pc in current["per_case"]}
    regressed = [pc for pid, pc in cur_map.items() if base_map.get(pid) is True and not pc["passed"]]
    improved = [pid for pid, pc in cur_map.items() if base_map.get(pid) is False and pc["passed"]]
    added = [pid for pid in cur_map if pid not in base_map]
    removed = [pid for pid in base_map if pid not in cur_map]

    notes = []
    fp_base = baseline.get("cases_fingerprint")
    if fp_base and fp_base != cases_fingerprint():
        notes.append(f"⚠️ 用例集指纹与基线不同（基线 {fp_base} ≠ 当前 {cases_fingerprint()}）——用例本身被改过")
    if added:
        notes.append(f"新增用例（基线无状态，不计入回退/改善）：{'、'.join(added)}")
    if removed:
        notes.append(f"已删除用例（基线有状态）：{'、'.join(removed)}")

    if regressed:
        cat_names = {"normal": "正常", "boundary": "边界", "exception": "异常", "adversarial": "对抗"}
        by_cat: dict[str, list[str]] = {}
        for pc in regressed:
            by_cat.setdefault(cat_names.get(pc["category"], pc["category"]), []).append(
                f"{pc['id']}（{'；'.join(pc['failed']) or '原因未给出'}）")
        detail = "\n".join(f"- {cat}：{items}" for cat, items in by_cat.items())
        text = (head
                + f"与基线比对：**差于基线** ❌（逐用例回退 {len(regressed)} 条"
                + (f"，尽管总数相同 {current_n}={baseline_n}" if current_n == baseline_n else "")
                + "）\n" + detail + "\n"
                + "处理：先弄清回退原因（提示词改动？用例改动？判据改动？），修回来，或经人工确认后 --update-baseline 接受新基线。")
        return (text + ("\n" + "\n".join(notes) if notes else "")), "1"
    if improved:
        text = (head + f"与基线比对：**好于基线** 📈（新通过：{'、'.join(improved)}）\n"
                + "注意：基线不会自动上涨。确认后 --update-baseline 显式更新。")
        return (text + ("\n" + "\n".join(notes) if notes else "")), "0"
    text = head + "与基线比对：**逐用例持平** ✅（每条用例状态与基线完全一致）"
    return (text + ("\n" + "\n".join(notes) if notes else "")), "0"


def _failed_detail(current: dict) -> str:
    regressed = [f"{pc['id']}（{'；'.join(pc['failed'])}）" for pc in current["per_case"] if not pc["passed"]]
    return "；".join(regressed) if regressed else "（无逐用例明细）"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="prompt-eval 自动回归：与基线比对，差于基线则退出码 1")
    parser.add_argument("--update-baseline", action="store_true",
                        help="把本次成绩写为新基线（改基线的唯一方式）")
    parser.add_argument("--baseline", type=str, default=None,
                        help="基线文件路径（默认：offline→baseline.json，live→baseline_live.json）")
    args = parser.parse_args(argv)

    try:
        if args.baseline:
            baseline_path = Path(args.baseline)
        else:
            mode = (os.environ.get("PAI_EVAL_BACKEND") or "offline").strip().lower()
            baseline_path = LIVE_BASELINE if mode == "live" else DEFAULT_BASELINE
        current = run_current()

        if args.update_baseline:
            write_baseline(baseline_path, current)
            print(
                f"基线已更新: {baseline_path}\n"
                f"新基线：{current['passed']}/{current['total']}（{date.today().isoformat()}）"
            )
            return 0

        baseline = load_baseline(baseline_path)
        text, code = render_verdict(current, baseline, load_cases(CASES_PATH))
        print(text)
        return int(code)
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
