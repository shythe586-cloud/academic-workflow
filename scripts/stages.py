"""Read a manuscript outline and select the requested writing rounds without editing it."""
import argparse
import json
from pathlib import Path
import re


def awaiting_confirmation(note):
    # Only for legacy rows without a structured approval marker.
    note = re.sub(r'(?:无须|无需|不需要|不用|不必|不要|免于)(?:再次|再|额外|另行|等待|本人|用户|明确|手动|我的|我|\s)*'
                  r'(?:确认|同意|批准|审核|审批)', '', note)
    return bool(re.search(
        r"待确认|待审批|待批准|未(?:经|获|明确)?(?:确认|同意|批准)|"
        r"(?:等(?:待)?|须|需|先由|要我)[^。；\n]{0,12}(?:确认|同意|批准|审核|审批)|"
        r"(?:确认|同意|批准)(?:后|了)?才(?:能|可)?(?:写|进|做|继续|开始)|"
        r"(?:确认|同意|批准|审核)(?:之)?前[，,、\s]*(?:禁止|不能|不得|不要|暂停|不许)",
        note))


def approval(state,note):
    marks = re.findall(r'审批\s*=\s*([^，,。；;、\s\]】]*)',note)
    if marks:
        if len(marks)!=1 or marks[0] not in {'待批准','已批准','无需'}:
            raise ValueError('审批标记不唯一或有误，请核对本轮审批')
        if state=='待确认' and marks[0]!='待批准':
            raise ValueError('待确认与审批标记矛盾，请核对本轮审批')
        return marks[0]
    return '待批准' if state=='待确认' or awaiting_confirmation(note) else '未标记'


def missing_record(key, value):
    """Reject placeholders without prescribing the wording of substantive findings."""
    note = re.sub(r'\s+', '', value).rstrip('。.!！?？,，、;；:：…')
    if not note or note in {'无', '—', '已完成', '完成'}:
        return True
    if note.startswith(('待补', '待定', '待确认', '进行中', '待复核', '待开始', '未完成', '尚未完成')):
        return True
    if key != '自审':
        return False
    action = r'(?:自审|自查|核查|核对|复核|检查|审核)'
    if re.match(rf'^(?:全文|整稿|本稿)?(?:尚未|还未|未|没有|待)(?:进行|完成)?{action}', note):
        return True
    status = rf'(?:已|已经)?(?:完成)?{action}(?:完毕|完成|通过)?|(?:已)?完成|无问题|通过|(?:未发现|没有|无)(?:明显|任何)?问题'
    return all(re.fullmatch(status, part) for part in re.split(r'[。.,，、;；:：!！]+', note) if part)


def check_project(text, before, prior_draft=False):
    """Report missing records. The caller still verifies the cited work."""
    sections = re.split(r"(?m)^### 项目阶段[ \t]*$", text)
    if len(sections) != 2:
        raise ValueError("需要唯一的项目阶段小节，旧格式请直接核对已有成果")
    section = re.split(r"(?m)^#{1,3} ", sections[1], maxsplit=1)[0]
    required = ['拆题', '取材', '论证', '提纲']
    if prior_draft:
        required.insert(1, '旧稿取舍')
    if before == 'delivery':
        required.extend(['正文', '自审'])
    records = {}
    for key, value in re.findall(r"(?m)^- ([^：:\n]+)[：:](.*)$", section):
        key = key.strip()
        if key in required:
            if key in records:
                raise ValueError(f"请核对重复的阶段记录：{key}")
            records[key] = value.strip()
    missing = [key for key in required if missing_record(key, records.get(key, ''))]
    return dict(before=before, missing=missing, records=records)


def plan(text, rounds=None, status=False):
    sections = re.split(r"(?m)^### 分轮写作进度[ \t]*$", text)
    if len(sections) != 2:
        raise ValueError("需要唯一的分轮写作进度小节")
    section = re.split(r"(?m)^#{1,3} ", sections[1], maxsplit=1)[0]
    cursor = re.findall(r"(?m)^接续轮次：(\d+|完成)[ \t]*$", section)
    if len(cursor) != 1:
        raise ValueError("请核对接续轮次")
    decisions = re.findall(r"(?m)^[ \t]*当前待决[ \t]*[：:](.*)$", section)
    if len(decisions) > 1 or (decisions and not decisions[0].strip()):
        raise ValueError("当前待决记录重复或为空，请注明具体事项或填无")
    decision = decisions[0].strip() if decisions else None
    if decision == "无":
        decision = None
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
        if not task or state not in {"待开始", "进行中", "已完成", "待补", "待复核", "待确认"}:
            raise ValueError(f"请核对第 {number} 轮的任务与状态")
        rows[int(number)] = dict(task=task, methods=methods, state=state, note=note,
                                 approval=approval(state,note))
    if not rows:
        raise ValueError("未找到轮次")
    issues = {}
    waiting = [n for n,row in rows.items() if row['approval']=='待批准']
    for n, row in rows.items():
        state = row["state"]
        if state in {"待补", "待复核", "待确认"} or n in waiting:
            issues[n] = dict(task=row["task"], state=state, approval=row['approval'],
                             reason=row["note"] or "详见原稿和用户要求")
    pending = [n for n, row in rows.items() if row["state"] != "已完成" or n in waiting]
    resume = None if cursor[0] == "完成" else int(cursor[0])
    if (pending and resume not in pending and not (resume is None and set(pending) == set(waiting))) or (not pending and resume is not None):
        raise ValueError("接续轮次与完成记录冲突，请核对实际成果")
    selected = rounds if rounds is not None else ([resume] if resume and not status else [])
    if any(n not in rows for n in selected) or len(set(selected)) != len(selected):
        raise ValueError("请检查轮次是否超出范围或重复")
    # An explicit round number cannot bypass a required decision.
    if decision or waiting:
        selected = []
    return dict(completed=len(rows) - len(pending), total=len(rows), resume=resume,
                pending=pending, selected=selected, decision=decision, waiting=waiting, issues=issues,
                details=rows if status else {n: rows[n] for n in dict.fromkeys(selected + waiting)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outline", type=Path)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--status", action="store_true")
    options.add_argument("--rounds", nargs="+", type=int)
    options.add_argument("--before", choices=('draft', 'delivery'))
    parser.add_argument("--prior-draft", action="store_true")
    args = parser.parse_args()
    if args.prior_draft and not args.before:
        parser.error('--prior-draft 需要配合 --before 使用')
    try:
        text = args.outline.read_text(encoding="utf-8-sig")
        data = (check_project(text, args.before, args.prior_draft) if args.before
                else plan(text, args.rounds, args.status))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(data, ensure_ascii=False, indent=2))
    if data.get("missing"):
        raise SystemExit(1)
