"""Sync the WPS response worksheet into the existing roster. Dry run by default."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
DOC = (ROOT / "references/student-workbook.md").read_text(encoding="utf-8")
BOOK = re.search(r'https://365\.kdocs\.cn/l/\w+', DOC)[0]
FORM = "INTAKE_FORM_ID"
TITLE = "竞赛队员入训登记问卷"
FOLDER = dict(drive_id="DRIVE_ID", parent_id="FOLDER_ID")
ROSTER = "队员编号 专业 年级 入训日期 意向赛项 擅长技能 可训练时段 心理素质 培养梯队 教练备注".split()
SKILLS = "队员编号 意向赛项 技能类型 技能名称 学生自评（0–4） 任务经历与本人贡献 自评佐证编号 摸底记录编号 测试日期 测试任务与验收条件 教练评分（0–4） 测评证据编号 安全检查 评阅教练 核验状态".split()


def api(action, **params):
    cli = shutil.which("kdocs-cli") or next((str(p) for base in
        [Path.home(), Path(os.getenv("LOCALAPPDATA", "."))]
        for p in [base/".local/bin/kdocs-cli.exe", base/"kdocs-cli/bin/kdocs-cli.exe"]
        if p.is_file()), None)
    if not cli:
        raise RuntimeError("请先运行 connect-kdocs.cmd")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"params.json"
        path.write_text(json.dumps(params, ensure_ascii=False), encoding="utf-8")
        p = subprocess.run([cli, *action.split(), "--file", str(path)],
                           capture_output=True, timeout=65)
    if p.returncode:
        raise RuntimeError(action + " 失败，请核对网络和 WPS 授权")
    data = json.loads(p.stdout)
    if data.get("code", 0) or data.get("result", "ok") != "ok":
        raise RuntimeError(action + " 返回异常")
    return data


def sheets(url):
    return api("sheet get-sheets-info", url=url)["detail"]["sheetsInfo"]


def rows(url, sheet, limit=None, cells_out=None):
    end = sheet["rowTo"] + 1
    width = sheet["colTo"] + 1
    if width > 200:
        raise RuntimeError("工作表列数异常")
    result = []
    for start in range(0, min(end, limit or end), 100):
        stop = min(start+100, end, limit or end)
        cells = api("sheet get-range-data", url=url, worksheet_id=sheet["sheetId"],
                    range=dict(rowFrom=start, rowTo=stop-1, colFrom=0, colTo=width-1))
        result.extend([[""]*width for _ in range(start, stop)])
        for c in cells["detail"]["rangeData"]:
            if cells_out is not None:
                cells_out[c["rowFrom"],c["colFrom"]] = c
            result[c["rowFrom"]][c["colFrom"]] = str(c.get("cellText", "")).strip()
    return result


def norm(s):
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", s)).lower()


def columns(header, questions):
    indices = []
    for q in questions:
        matches = [i for i, h in enumerate(header) if norm(q) in norm(h)]
        if len(matches) != 1:
            return None
        indices.extend(matches)
    return indices if len(set(indices)) == len(questions) and len(questions) in (23,24) else None


def source(url):
    form = api("form get-form-info", form_id=FORM)
    if form["sid"] != "INTAKE_SID" or form["title"] != TITLE:
        raise RuntimeError("问卷身份不匹配")
    questions = [q["question"] for q in form["questions"]]
    if (len(questions) not in (23,24) or "限时" not in questions[22]
            or (len(questions)==24 and "心理素质自评" not in questions[23])
            or "队员编号" not in questions[0]) or any(
        "技能 "+str(i+1) not in questions[6+i*5] for i in range(3)):
        raise RuntimeError("问卷结构变化，请复核")
    if not url:
        files = api("drive list-files", **FOLDER)["items"]
        links = [f["link_url"] for f in files if f["name"].lower().endswith(
            (".xlsx", ".ksheet", ".et", ".xls"))]
        if not links:
            return None
        if len(links) != 1:
            raise RuntimeError("目录内有多张表，请指定答卷汇总表")
        url = links[0]
    found = []
    for sheet in sheets(url):
        if sheet["isEmpty"] or sheet["colTo"] < 22:
            continue
        for i, header in enumerate(rows(url, sheet, 5)):
            indexes = columns(header, questions)
            if indexes:
                found.append((sheet, i, indexes, header))
    if len(found) != 1:
        raise RuntimeError("未唯一匹配题目，请复核汇总表表头")
    sheet, i, indexes, header = found[0]
    stamp = next((j for j,h in enumerate(header) if h in
                  ("提交时间", "填写时间", "提交日期", "提交答卷时间")), None)
    return [(n, [r[j] for j in indexes], r[stamp] if stamp is not None else "")
            for n,r in enumerate(rows(url, sheet), 1) if n > i+1 and any(r)]


def profile(a, stamp):
    uid, major, grade, event, other, hours = a[:6]
    if not re.fullmatch(r"[\w][\w-]{0,63}", uid):
        raise ValueError("编号缺失或格式错误")
    if not event or event.startswith("其他"):
        event = other
    date = re.search(r"(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})", stamp)
    day = dt.date(*map(int, date.groups())) if date else dt.datetime.now(
        dt.timezone(dt.timedelta(hours=8))).date()
    groups = [a[i:i+5] for i in (6, 11, 16)]
    groups += [[p.strip() for p in re.split("[|｜]", line, 4)]
               for line in a[21].splitlines() if line.strip()]
    details, issues = {}, []
    if not all((major, grade, event)):
        issues.append("基本资料缺项")
    for g in groups:
        if not any(g):
            continue
        if len(g) != 5 or not g[2]:
            issues.append("技能格式待核")
            continue
        contest, category, name, rating, evidence = g
        contest = contest or event
        score = re.match(r"^([0-4])(?=$|[^\d.])", rating)
        if not score or not category:
            issues.append("技能类型或自评待核")
        key = (contest, name)
        row = [uid, contest, category, name, score[1] if score else "", evidence] + [""]*8 + ["未测"]
        if key in details and row != details[key]:
            issues.append("技能重复冲突")
        details.setdefault(key, row)
    names = "、".join(dict.fromkeys(name for _, name in details))
    person = [uid, major, grade, day.strftime("%Y/%m/%d"), event, names, hours,
              "自述："+a[22] if a[22] else "", "", ""]
    if len(a)==24:
        match = re.match(r"^([1-5])分", a[23])
        if not match and a[23] and "不计分" not in a[23]:
            issues.append("心理素质自评格式待核")
        person.append(match[1] if match else "")
    return person, list(details.values()), issues


def append(sheet, row, check):
    # The WPS add-row endpoint uses formula fields even for text.
    data = [dict(op_type="cell_operation_type_formula", col=i,
                 formula="'"+v if v.startswith(("=", "+", "-", "@")) or
                 (i == 0 and v.isdigit()) else v)
            for i,v in enumerate(row) if v]
    api("sheet add-row", url=BOOK, worksheet_id=sheet["sheetId"], range_data=data)
    current = next(s for s in sheets(BOOK) if s["sheetId"] == sheet["sheetId"])
    if not check(rows(BOOK, current)[1:]):
        raise RuntimeError("追加后回读不一致，请核查，未重发")


def sync(answers, roster, skills, mapping, write):
    counts = dict(new=0, skills=0, skipped=0, review={})
    for n,a,stamp in answers:
        try:
            person, details, issues = profile(a, stamp)
        except ValueError:
            counts["review"][n] = ["编号或日期异常"]
            continue
        uid = person[0].casefold()
        old = [r for r in roster if r[0].casefold() == uid]
        if any((r[1],r[2]) not in mapping for r in details):
            issues.append("赛项与技能类型待核")
        if old:
            counts["skipped"] += 1
            if (len(old)!=1 or old[0][:3]+old[0][4:8] != person[:3]+person[4:8]
                    or (person[10:] and old[0][10:11]!=person[10:11])):
                counts["review"][n] = ["已有编号，保留原档"]
                continue
        else:
            write("队员名册", person, lambda rs: any(
                r[:3]+r[4:8] == person[:3]+person[4:8]
                and (not person[10:] or r[10:11]==person[10:11]) for r in rs))
            roster.append(person)
            counts["new"] += 1
        for detail in details:
            prior = [r for r in skills if r[0].casefold()==uid and
                     r[1]==detail[1] and r[3]==detail[3]]
            if prior:
                if not any(r[:6]==detail[:6] for r in prior):
                    issues.append("已有技能，保留原评估")
                continue
            if detail[4]:
                detail.extend([detail[4],detail[4],"0","","入训自评"])
            write("技能评估", detail, lambda rs: any(
                r[:6]==detail[:6] and r[14]=="未测" and
                (not detail[4] or r[15:17]==detail[15:17]) for r in rs))
            skills.append(detail)
            counts["skills"] += 1
        if issues:
            counts["review"][n] = sorted(set(issues))
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--source", default="https://www.kdocs.cn/l/INTAKE_SHEET")
    parser.add_argument("--check-target", action="store_true")
    parser.add_argument("--verify-sample", action="store_true",
                        help="仅同步已核实的虚构联调样例，拒绝缺项或重复答卷")
    args = parser.parse_args()
    answers = source(args.source)
    if args.verify_sample:
        answers = [r for r in answers or [] if r[1][0] == "TEST-AUTO-1216-01"]
        if len(answers) != 1:
            raise RuntimeError("样例不存在或重复")
        person, details, issues = profile(answers[0][1], answers[0][2])
        if (issues or person[1:5] != ["智能网联汽车（虚构测试）", "二年级",
                                      "2026/12/16", "智能网联汽车赛项"]
                or len(details) != 1 or details[0][1:5] != [
                    "智能网联汽车赛项", "感知与传感器", "传感器应用", "3"]):
            raise RuntimeError("样例与预期不符，已停止")
    if answers is None and not args.check_target:
        print("WAITING_SOURCE 未发现在线汇总表")
        return
    if answers == [] and not args.check_target:
        print("EMPTY 暂无答卷")
        return
    tabs = {s["sheetName"]:s for s in sheets(BOOK)}
    tables = []
    for name, fields in [("队员名册",ROSTER + (["心理素质自评（1–5）"] if answers and len(answers[0][1])==24 else [])), ("技能评估",SKILLS+["初始技能水平（0–4）","当前技能水平（0–4）","有效训练次数","最近训练时间","当前水平依据"]),
                         ("赛项技能映射",["意向赛项","技能类型"])]:
        table = rows(BOOK, tabs[name])
        if table[0][:len(fields)] != fields:
            raise RuntimeError(name+"表头变化")
        tables.append(table[1:])
    if answers is None:
        print("WAITING_SOURCE 未发现在线汇总表，档案表检查通过")
        return
    def write(name, row, check):
        if args.apply:
            append(tabs[name], row, check)
    result = sync(answers, tables[0], tables[1], {tuple(r[:2]) for r in tables[2]}, write)
    print("APPLY" if args.apply else "PREVIEW", json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    if os.name == "nt":
        import msvcrt
        lock = open(Path(tempfile.gettempdir())/("wps-"+FORM+".lock"), "a+b")
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    main()
