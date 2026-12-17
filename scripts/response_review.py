"""AI reads only the narrative. All online output except quoted emotion uses fixed values."""
import argparse
import hashlib
import json
import re
import sync_intake as s

HEAD = s.ROSTER + ["心理素质自评（1–5）","情绪自述","心理素质AI建议分（1–5）",
                   "AI评分依据或追问","复核状态","心理素质教练复核分（1–5）"]
RULES = {
 "stop": (1,"明确中断且未恢复或求助"),
 "guided": (2,"在他人提醒或带领下恢复任务"),
 "act": (3,"主动调整、沟通或求助并继续推进"),
 "check": (4,"主动调整并核对效果，按反馈改进"),
 "learn": (5,"验证效果并提炼出可复用的具体方法"),
 "context": (None,"请补充当时遇到了什么具体困难"),
 "action": (None,"请补充你本人做了什么，以及得到哪些帮助"),
 "unclear": (None,"描述有歧义，请教练核对事件经过"),
}


def fetch():
    tab = next(t for t in s.sheets(s.BOOK) if t["sheetName"]=="队员名册")
    data = s.rows(s.BOOK,tab)
    if data[0][:10]!=s.ROSTER:
        raise RuntimeError("名册表头变化")
    return tab,data


def patch(tab, changes):
    if not changes:
        return
    ops = [dict(op_type="cell_operation_type_formula",row_from=r,row_to=r,
                col_from=c,col_to=c,formula=str(v)) for r,c,v in changes]
    s.api("sheet range-data-batch-update",url=s.BOOK,worksheet_id=tab["sheetId"],range_data=ops)
    _,now = fetch()
    if any(now[r][c]!=str(v) for r,c,v in changes):
        raise RuntimeError("回读不符，请核对，未重发")
    print("verified", len(changes))


def candidates(data):
    for i,r in enumerate(data[1:],1):
        if not r[0] or not r[7].startswith("自述：") or any(r[11:16]):
            continue
        story = r[7][3:].strip()
        key = hashlib.sha256(json.dumps([i,r[0],story,r[10]]).encode()).hexdigest()[:20]
        yield key,i,story


def assess(row,story,code,emotion):
    score,note = RULES[code]
    if emotion != "未提及" and (emotion not in story or not re.fullmatch(r"[\u4e00-\u9fff]{1,10}",emotion)):
        raise ValueError("只能摘录原文中的情绪词")
    if score and not story:
        raise ValueError("缺少经历")
    state = "待教练复核" if score else "待补充"
    if score and row[10] in list("12345") and abs(int(row[10])-score)>=2:
        state="自评差异≥2，优先复核"
    return [emotion,score,note,state]


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["init","pending","record"])
    p.add_argument("entries",nargs="*",help="key/code/emotion")
    args=p.parse_args()
    tab,data=fetch()
    if args.mode=="init":
        if data[0][:16]==HEAD:
            print("headers verified")
            return
        if any(any(r[10:16]) for r in data):
            raise RuntimeError("目标区域已有数据，停止")
        patch(tab,[(0,c,HEAD[c]) for c in range(10,16)])
        return
    if data[0][:16]!=HEAD:
        raise RuntimeError("量化字段未匹配")
    pending={k:(i,t) for k,i,t in candidates(data)}
    if args.mode=="pending":
        print(json.dumps([dict(key=k,story=t) for k,(i,t) in list(pending.items())[:20]],ensure_ascii=False))
        return
    changes=[]
    for entry in args.entries:
        key,code,emotion=entry.split("/")
        i,story=pending.pop(key)
        values=assess(data[i],story,code,emotion)
        changes.extend((i,c,v) for c,v in enumerate(values,11) if v is not None)
    patch(tab,changes)


if __name__=="__main__":
    main()
