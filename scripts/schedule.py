"""Schedule a team's training and populate the bundled Word template."""

import argparse
import json
import os
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

from docx import Document
from docx.table import Table


DEFAULT_BLOCKS = {
    "am": ["上午", "8:50–11:40", 4],
    "pm": ["下午", "14:00–15:20", 2],
    "evening": ["晚上", "18:00–19:30", 2],
}
TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "竞赛训练方案(1).docx"


def schedule(config):
    start, end = (date.fromisoformat(config[key]) for key in ("start", "end"))
    if end < start:
        raise ValueError("训练结束日期早于开始日期")
    blocks = config.get("blocks", DEFAULT_BLOCKS)
    if set(blocks) != set(DEFAULT_BLOCKS):
        raise ValueError("blocks 应包含 am、pm、evening")
    for label, hours, capacity in blocks.values():
        if type(capacity) is not int or capacity < 1:
            raise ValueError(f"{label} {hours} 的节数容量应为正整数")
    coaches = {coach["name"]: coach for coach in config["coaches"]}
    if not coaches or len(coaches) != len(config["coaches"]) or "" in coaches:
        raise ValueError("至少提供一位教练，每位教练的姓名必须唯一")
    rest = {date.fromisoformat(day) for day in config.get("rest", [])}
    dates = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
    slots = [(day, block) for day in dates if day not in rest for block in DEFAULT_BLOCKS]
    slot_order = {slot: index for index, slot in enumerate(slots)}
    availability = []
    free = {}
    for day, block in slots:
        states = {
            name: coach["days"].get(day.isoformat(), {}).get(block, "unknown")
            for name, coach in coaches.items()
        }
        if set(states.values()) - {"free", "busy", "unknown"}:
            raise ValueError(f"{day} {block} 包含无效课表状态")
        free[day, block] = {name for name, state in states.items() if state == "free"}
        availability.append({"date": day.isoformat(), "block": block, "states": states})

    assigned = {}
    completed = {}
    pending = []
    seen = set()
    for task in config.get("tasks", []):
        task_id, title, periods = (task[key] for key in ("id", "title", "periods"))
        candidates = list(dict.fromkeys(task["candidates"]))
        required = list(dict.fromkeys(task.get("required", [])))
        after = task.get("after", [])
        if not task_id or not title or task_id in seen or type(periods) is not int or periods < 1:
            raise ValueError(f"任务 {task_id} 缺少标题、编号重复或节数无效")
        if not candidates or set(candidates) - coaches.keys() or set(required) - set(candidates):
            raise ValueError(f"任务 {task_id} 的候选或共训教练名单无效")
        if set(after) - seen:
            raise ValueError(f"任务 {task_id} 引用了未在前面定义的任务")
        seen.add(task_id)
        fixed_date = date.fromisoformat(task["date"]) if "date" in task else None
        fixed_block = task.get("block")
        if fixed_block is not None and fixed_block not in blocks:
            raise ValueError(f"任务 {task_id} 的固定时段无效")
        if set(after) - completed.keys():
            pending.append({"id": task_id, "title": title, "reason": "前置任务尚未排入"})
            continue
        earliest = max((completed[item] for item in after), default=-1)
        reason = "日期范围内没有符合日期和节数要求的时段"
        for slot in slots:
            day, block = slot
            if fixed_date and day != fixed_date or fixed_block and block != fixed_block:
                continue
            if periods > blocks[block][2] or slot_order[slot] <= earliest:
                continue
            reason = "可容纳的时段已占用，或指定教练有课、可用性待确认"
            if slot in assigned:
                continue
            available = [name for name in candidates if name in free[slot]]
            selected = required if required else available[:1]
            if not selected or set(selected) - free[slot]:
                continue
            assigned[slot] = {
                "id": task_id, "title": title, "periods": periods, "coaches": selected,
            }
            completed[task_id] = slot_order[slot]
            break
        else:
            pending.append({"id": task_id, "title": title, "reason": reason})

    report = {
        "sources": {name: coach.get("source", "") for name, coach in coaches.items()},
        "assigned": [
            {"date": day.isoformat(), "block": block, **task}
            for (day, block), task in sorted(assigned.items(), key=lambda item: slot_order[item[0]])
        ],
        "pending": pending,
        "availability": availability,
    }
    return start, end, blocks, rest, assigned, report


def replace_text(paragraph, text):
    runs = paragraph.runs
    if not runs:
        paragraph.add_run(text)
        return
    runs[0].text = text
    for run in runs[1:]:
        run.text = ""


def fill_cell(cell, text):
    replace_text(cell.paragraphs[0], text)
    for paragraph in cell.paragraphs[1:]:
        paragraph._element.getparent().remove(paragraph._element)


def word_plan(config, start, end, blocks, rest, assigned):
    document = Document(TEMPLATE)
    week_template = deepcopy(document.tables[1]._tbl)
    original_paragraphs = document.paragraphs
    headings = original_paragraphs[:3]
    texts = [
        f"附件1  {config['project']}训练计划",
        f"（{start:%Y.%m.%d}—{end:%Y.%m.%d}）",
        f"项目：{config['project']}",
    ]
    for paragraph, text in zip(headings, texts):
        replace_text(paragraph, text)
    for table in document.tables:
        table._tbl.getparent().remove(table._tbl)
    for paragraph in original_paragraphs[3:]:
        paragraph._element.getparent().remove(paragraph._element)

    monday = start - timedelta(days=start.weekday())
    week = 1
    while monday <= end:
        if week > 1:
            divider = document.add_paragraph()
            divider.paragraph_format.page_break_before = True
            divider.paragraph_format.keep_with_next = True
        element = deepcopy(week_template)
        document._body._element.insert_element_before(element, "w:sectPr")
        table = Table(element, document._body)
        sunday = monday + timedelta(days=6)
        fill_cell(table.cell(0, 0), f"第{week}周")
        first, last = max(start, monday), min(end, sunday)
        fill_cell(table.cell(0, 1), f"{first.month}月{first.day}日至{last.month}月{last.day}日")
        for row, block in enumerate(DEFAULT_BLOCKS, start=2):
            label, hours, _ = blocks[block]
            fill_cell(table.cell(row, 0), f"{label}{hours}")
        for column, weekday in enumerate("一二三四五六日", start=1):
            day = monday + timedelta(days=column - 1)
            inside = start <= day <= end
            fill_cell(table.cell(1, column), f"周{weekday}{day.month}.{day.day}" if inside else f"周{weekday}")
            if inside and day in rest:
                fill_cell(table.cell(2, column).merge(table.cell(4, column)), "休息")
                continue
            for row, block in enumerate(DEFAULT_BLOCKS, start=2):
                # The source template merges weekend cells for rest. Open them for active dates.
                table.rows[row]._tr.tc_lst[column].vMerge = None
                task = assigned.get((day, block))
                text = ""
                if task:
                    names = "、".join(task["coaches"])
                    text = f"{task['title']}（{task['periods']}节）\n{names}"
                fill_cell(table.cell(row, column), text)
        monday += timedelta(days=7)
        week += 1
    return document


def write_atomic(target, write):
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        write(temporary_path)
        os.replace(temporary_path, target)
    finally:
        temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report_path = args.output.with_suffix(".report.json")
    paths = {path.resolve() for path in (TEMPLATE, args.input, args.output, report_path)}
    if args.output.suffix.lower() != ".docx" or len(paths) != 4:
        parser.error("请指定独立的 .docx 输出路径")
    try:
        config = json.loads(args.input.read_text(encoding="utf-8-sig"))
        start, end, blocks, rest, assigned, report = schedule(config)
        document = word_plan(config, start, end, blocks, rest, assigned)
        write_atomic(args.output, document.save)
        report_text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        write_atomic(report_path, lambda path: path.write_text(report_text, encoding="utf-8"))
    except (KeyError, ValueError, TypeError, OSError) as error:
        parser.exit(2, f"{error}\n")
    print(f"Scheduled: {len(assigned)}. Pending: {len(report['pending'])}.")


if __name__ == "__main__":
    main()
