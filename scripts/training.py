"""Import WPS training submissions and maintain per-skill daily progress."""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import tempfile
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sync_intake as s
from response_review import HEAD as ROSTER_HEAD

COUNT_COLUMNS = ["总训练次数","近一月训练次数"]

TZ = dt.timezone(dt.timedelta(hours=8))
SRC = "https://www.kdocs.cn/l/TRAINING_SHEET"
FORM = json.loads((s.ROOT/"assets/training-form.json").read_text(encoding="utf-8"))
QUESTIONS = [q["question"] for q in FORM["questions"][:12]]  # Keep IDs independent of pictures and expiring URLs.
PHOTO = FORM["questions"][12]["question"]
LOG = ["记录编号","提交时间","队员编号","训练开始时间","时长（分钟）","赛项","技能名称",
       "实操项目与目标","训练工单编号","本人步骤与分工","完成自评（0–4）","验收结果与依据",
       "证据编号","问题与改进计划","教练复核分（0–4）","复核教练","教练处理（可填作废）","计入状态"]
EXTRA = ["初始技能水平（0–4）","当前技能水平（0–4）","有效训练次数","最近训练时间","当前水平依据"]
LEVELS = set("01234")


def stamp(value):
    digits = re.findall(r"\d+",value)
    if len(digits) not in (3,5,6):
        raise ValueError("日期")
    return dt.datetime(*map(int,digits),tzinfo=TZ)


def key(uid,event,name):
    return tuple(re.sub(r"\s+","",x).casefold() for x in (uid,event,name))


def read_source(photos=None):
    if not SRC:
        raise RuntimeError("训练汇总表尚未关联")
    matches = []
    for tab in s.sheets(SRC):
        if tab["isEmpty"] or tab["colTo"] < 11:
            continue
        cells = {}
        data = s.rows(SRC,tab,cells_out=cells)
        for n,h in enumerate(data[:5]):
            if "提交时间" in h and all(h.count(q)==1 for q in QUESTIONS):
                image_col = next((i for i,x in enumerate(h) if x.strip().startswith("训练成果图片")), None)
                matches.append((data[n+1:],h.index("提交时间"),[h.index(q) for q in QUESTIONS],cells,image_col,n+1))
    if len(matches)!=1:
        raise RuntimeError("训练答卷表头无法唯一匹配")
    rows,timecol,cols,cells,image_col,start=matches[0]
    for number,r in enumerate(rows,start):
        if not any(r):
            continue
        a=[r[i] for i in cols]
        rid="TR-"+hashlib.sha256(json.dumps([r[timecol],a],ensure_ascii=False).encode()).hexdigest()[:20]
        if photos is not None and image_col is not None:
            cell=cells.get((number,image_col),{})
            if r[image_col] or cell.get("isCellPic") or cell.get("picData") or cell.get("hyperlink"):
                photos[rid]=cell
        match=re.match(r"^([0-4])(?:\s|$)",a[8])
        if match:
            a[8]=match[1]
        yield [rid,r[timecol]]+a+[""]*4


def calculate(skills, logs, now):
    base={}
    for i,r in enumerate(skills[1:],1):
        k=key(r[0],r[1],r[3])
        if not all(k):
            continue
        if k not in base or (base[k][1]=="" and (r[15] or r[4]) in LEVELS):
            base[k]=(i,r[15] or (r[4] if r[4] in LEVELS else ""))
    grouped=defaultdict(list)
    seen=set()
    statuses={}
    for i,r in enumerate(logs[1:],1):
        if not any(r[:17]):
            continue
        k=key(r[2],r[5],r[6])
        try:
            if r[16]=="作废":
                raise ValueError("已作废")
            if k not in base:
                raise ValueError("待核：编号、赛项或技能未匹配")
            if not all(r[c] for c in [0,3,4,7,9,11]):
                raise ValueError("待核：缺训练信息或验收依据")
            try:
                t=stamp(r[3])
            except (ValueError,OverflowError):
                raise ValueError("待核：时间格式")
            if not re.fullmatch(r"[0-9]{1,4}",r[4]) or not 1<=int(r[4])<=1440 or t>now:
                raise ValueError("待核：训练时间或时长")
            if r[16] or (bool(r[14])!=bool(r[15])):
                raise ValueError("待核：教练处理或复核信息")
            score=r[14] or r[10]
            if score not in LEVELS:
                raise ValueError("待核：评分须为0至4")
            signature=(k,t,r[8] or r[7])
            if r[0] in seen or signature in seen:
                raise ValueError("待核：疑似重复")
            seen.update([r[0],signature])
            grouped[k].append((t,i,int(score),bool(r[14])))
            statuses[i]="有效·教练复核" if r[14] else "有效·学生自评"
        except ValueError as e:
            statuses[i]=str(e)
    values={}
    for k,(i,initial) in base.items():
        recent=sorted(grouped[k])[-3:]
        if recent:
            score=(Decimal(sum(x[2] for x in recent))/len(recent)).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
            verified=sum(x[3] for x in recent)
            values[i]=[initial,str(score.normalize()),str(len(grouped[k])),
                       recent[-1][0].strftime("%Y/%m/%d %H:%M"),
                       f"近{len(recent)}次均分，教练复核{verified}次"]
        else:
            values[i]=[initial,initial,"0","","入训自评" if initial else "待评"]
    return statuses,values


def session_counts(skills,logs,statuses,now):
    sessions=defaultdict(set)
    for i,status in statuses.items():
        if status.startswith("有效·"):
            row=logs[i]
            sessions[key(row[2],row[5],row[6])].add(stamp(row[3]))
    today=now.astimezone(TZ).date()
    start=today-dt.timedelta(days=29)
    for i,row in enumerate(skills[1:],1):
        skill_key=key(row[0],row[1],row[3])
        if all(skill_key):
            times=sessions[skill_key]
            yield i,20,len(times)
            yield i,21,sum(start<=t.date()<=today for t in times)


def equal(a,b):
    if a==b:
        return True
    if all(re.fullmatch(r"\d+(\.\d+)?",v) for v in (a,b)):
        return Decimal(a)==Decimal(b)
    try:
        return stamp(a)==stamp(b)
    except (ValueError,OverflowError):
        return False


def update(tab,data,changes):
    changes=[(i,j,str(v)) for i,j,v in changes if not equal(data[i][j],str(v))]
    if not changes:
        return 0
    before=s.rows(s.BOOK,tab) if not tab["isEmpty"] else data
    if before!=data:
        raise RuntimeError("写入前表格已变化，暂停并等待重试")
    for off in range(0,len(changes),100):
        ops=[dict(op_type="cell_operation_type_formula",row_from=i,row_to=i,
                  col_from=j,col_to=j,formula=v) for i,j,v in changes[off:off+100]]
        s.api("sheet range-data-batch-update",url=s.BOOK,worksheet_id=tab["sheetId"],range_data=ops)
    after=table(tab["sheetName"])[1]
    if any(not equal(next(iter(after[i][j:j+1]),"") if i<len(after) else "",v)
           for i,j,v in changes):
        raise RuntimeError("写入回读不符")
    return len(changes)


def table(name):
    tab=next(t for t in s.sheets(s.BOOK) if t["sheetName"]==name)
    return tab, ([] if tab["isEmpty"] else s.rows(s.BOOK,tab))


def ensure(name,head,offset,init):
    tab,data=table(name)
    if init and (not data or data[0][:len(head)]!=head):
        if (offset and (not data or data[0][:offset]!=head[:offset])) or any(any(r[offset:len(head)]) for r in data):
            raise RuntimeError("目标列非空或表头变化")
        ops=[dict(op_type="cell_operation_type_formula",row_from=0,row_to=0,
                  col_from=j,col_to=j,formula=head[j]) for j in range(offset,len(head))]
        s.api("sheet range-data-batch-update",url=s.BOOK,worksheet_id=tab["sheetId"],range_data=ops)
        tab,data=table(name)
    if not data or data[0][:len(head)]!=head:
        raise RuntimeError(name+"表头变化")
    return tab,data


def clear_legacy_counts():
    tab,roster=table("队员名册")
    if roster[0][:16]!=ROSTER_HEAD:
        raise RuntimeError("队员名册表头变化")
    if not any(any(row[16:18]) for row in roster):
        return 0
    if roster[0][16:18]!=COUNT_COLUMNS or any(
            value and not value.isdecimal() for row in roster[1:] for value in row[16:18]):
        raise RuntimeError("队员名册原统计区域有其他内容，停止清理")
    return update(tab,roster,[(i,j,"") for i,row in enumerate(roster)
                              for j,value in enumerate(row[16:18],16) if value])


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["init","import","daily","preview"])
    mode=parser.parse_args().mode
    lt,logs=ensure("训练记录",LOG,0,mode=="init")
    st,skills=ensure("技能评估",s.SKILLS+EXTRA,15,mode=="init")
    if mode in ("init","daily"):
        st,skills=ensure("技能评估",s.SKILLS+EXTRA+COUNT_COLUMNS,20,True)
    photos={}
    added=0
    error=None
    if not SRC and mode!="init":
        print("WAITING_SOURCE 仅刷新工作簿已有记录")
    if mode!="init" and SRC:
        seen={r[0] for r in logs[1:]}
        try:
            for r in read_source(photos):
                if r[0] in seen:
                    continue
                if mode!="preview":
                    s.append(lt,r,lambda rs:any(x[0]==r[0] for x in rs))
                seen.add(r[0])
                added+=1
                logs.append(r)
        except Exception as exc:
            error=exc
        if mode!="preview":
            lt,logs=ensure("训练记录",LOG,0,False)
    if photos and mode!="preview" and not error:
        lt,logs=ensure("训练记录",LOG+["训练图片"],18,True)
        changes=[(i,18,"有图") for i,r in enumerate(logs[1:],1) if r[0] in photos and not r[18]]
        if changes:
            update(lt,logs,changes)
            lt,logs=table("训练记录")
    now=dt.datetime.now(TZ)
    statuses,values=calculate(skills,logs,now)
    pending=[i+1 for i,v in statuses.items() if v.startswith("待核")]
    changed=0
    if mode!="preview":
        changed=update(lt,logs,[(i,17,v) for i,v in statuses.items()])
        if mode!="import":
            metrics=[(i,j,v) for i,row in values.items() for j,v in enumerate(row,15)]
            metrics.extend(session_counts(skills,logs,statuses,now))
            changed+=update(st,skills,metrics)
            if mode=="init":
                changed+=clear_legacy_counts()
    print(json.dumps(dict(added=added,review=pending,skills=len(values),changed_cells=changed)))
    if error:
        raise error


if __name__=="__main__":
    if os.name=="nt":
        import msvcrt
        lock=open(Path(tempfile.gettempdir())/"wps-training-TRAINING_FORM_ID.lock","a+b")
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    main()
