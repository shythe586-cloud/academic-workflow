"""Read a manuscript outline and select the requested writing rounds without editing it."""
import argparse
import json
from pathlib import Path
import re


def plan(text, rounds=None, status=False):
    sections = re.split(r"(?m)^### 分轮写作进度[ \t]*$", text)
    if len(sections) != 2:
        raise ValueError("需要唯一的分轮写作进度小节")
    section = re.split(r"(?m)^#{1,3} ", sections[1], maxsplit=1)[0]
    cursor = re.findall(r"(?m)^接续轮次：(\d+|完成)[ \t]*$", section)
    if len(cursor) != 1:
        raise ValueError("请核对接续轮次")
    rows = {}
    for line in section.splitlines():
        if not line.startswith("|"):
            continue
        fields = [v.strip() for v in line.strip().strip("|").split("|")]
        if fields[0] == "轮次" or re.fullmatch(r":?-+:?", fields[0]):
            continue
        if len(fields) != 5 or fields[0] != str(len(rows) + 1):
            raise ValueError(f"轮次或列数有误，请核对进度表第 {len(rows)+1} 项")
        number, task, methods, state, note = fields
        if not task or state not in {"待开始", "进行中", "已完成", "待补", "待复核"}:
            raise ValueError(f"请核对第 {number} 轮的任务与状态")
        rows[int(number)] = dict(task=task, methods=methods, state=state, note=note)
    if not rows:
        raise ValueError("未找到轮次")
    pending = [n for n, row in rows.items() if row["state"] != "已完成"]
    resume = None if cursor[0] == "完成" else int(cursor[0])
    if (pending and resume not in pending) or (not pending and resume is not None):
        raise ValueError("接续轮次与完成记录冲突，请核对实际成果")
    selected = rounds if rounds is not None else ([resume] if resume and not status else [])
    if any(n not in rows for n in selected) or len(set(selected)) != len(selected):
        raise ValueError("请检查轮次是否超出范围或重复")
    return dict(completed=len(rows) - len(pending), total=len(rows), resume=resume,
                pending=pending, selected=selected,
                details=rows if status else {n: rows[n] for n in selected})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outline", type=Path)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--status", action="store_true")
    options.add_argument("--rounds", nargs="+", type=int)
    args = parser.parse_args()
    try:
        data = plan(args.outline.read_text(encoding="utf-8-sig"), args.rounds, args.status)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(data, ensure_ascii=False, indent=2))
