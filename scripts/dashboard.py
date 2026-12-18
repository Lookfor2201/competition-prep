"""Local WPS dashboard with explicit, user-triggered synchronization."""
import subprocess
import sys
import threading
import datetime
import json
import os
import argparse
import secrets
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import webbrowser
from pathlib import Path
import training as t
import training_images as images
import sync_intake as s

OUTPUT = Path.cwd() / "学生训练看板.html"
TABLES = [
    ("队员名册", t.ROSTER_HEAD, [0,1,2,3,4,6,8,10,12,14,15]),
    ("技能评估", s.SKILLS+t.EXTRA+t.COUNT_COLUMNS, [0,1,2,3,10,14,15,16,18,19,20,21]),
    ("训练记录", t.LOG, [2,3,4,5,6,7,10,14,17]),
]


def read_snapshot(live=False):
    tabs = {tab['sheetName']:tab for tab in s.sheets(s.BOOK)}
    tables = []
    for name,headers,cols in TABLES:
        data = s.rows(s.BOOK,tabs[name])
        if data[0][:len(headers)] != headers:
            raise RuntimeError(name+"表头已变化，请先核对字段")
        selected = [r for r in data[1:] if r[cols[0]]]
        rows = [[r[c] for c in cols] for r in selected]
        if name == "队员名册":
            index = next((i for i,h in enumerate(data[0])
                          if h.strip() in ("姓名","学生姓名","队员姓名")), None)
            for r, result in zip(selected, rows):
                result.append(r[index].strip() if index is not None and index < len(r) else "")
        if name=="训练记录" and data[0][18:19]==["训练图片"]:
            for r,result in zip(selected,rows):
                result.append(r[0] if live and r[18]=="有图" and r[16]!="作废" else "")
        tables.append(rows)
    return dict(tables=tables, live=live, time=datetime.datetime.now(t.TZ).strftime("%Y-%m-%d %H:%M:%S"))


def render(live=False):
    snapshot = read_snapshot(live)
    template = (s.ROOT/"assets/dashboard.html").read_text(encoding="utf-8")
    payload = json.dumps(snapshot,ensure_ascii=False).replace("<",r"\u003c")
    return template.replace("__DATA__",payload), [len(x) for x in snapshot["tables"]]


def synchronize():
    # Reuse the scheduled jobs' file locks, validation and write verification.
    notes = []
    for label, script, mode in [("入队", "sync_intake.py", "--apply"),
                                ("训练", "training.py", "daily")]:
        try:
            result = subprocess.run([sys.executable, "-B", "-X", "utf8", script, mode],
                                    cwd=Path(__file__).resolve().parent, capture_output=True,
                                    check=True, timeout=600)
            output = result.stdout.decode("utf-8").strip()
            if output.startswith("EMPTY "):
                notes.append(label+"暂无答卷")
                continue
            stats = json.loads(output.splitlines()[-1].removeprefix("APPLY "))
            if mode == "--apply":
                notes.append(f"新增队员 {stats['new']} 人、技能 {stats['skills']} 项")
            else:
                notes.append(f"新增训练 {stats['added']} 条，训练及技能更新 {stats['changed_cells']} 格")
                if "WAITING_SOURCE" in output:
                    notes.append("训练问卷未连接")
            if stats["review"]:
                notes.append(f"{label}待核 {len(stats['review'])} 条")
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError):
            notes.append(label+"同步未完成，请检查授权、表头或稍后重试")
    return " · ".join(notes)


def serve(open_browser):
    route = "/" + secrets.token_urlsafe(24) + "/"
    busy = threading.Lock()

    class Dashboard(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if (self.path != route+"sync" or self.headers.get("Host") != authority
                    or self.headers.get("Origin") != "http://"+authority
                    or self.headers.get("X-Dashboard-Sync") != "1"):
                self.send_error(403)
                return
            if not busy.acquire(False):
                self.send_error(409)
                return
            try:
                message = synchronize()
                images.invalidate()
                try:
                    result = dict(message=message, snapshot=read_snapshot(True))
                except Exception:
                    result = dict(message=message+" · 回读失败，仍显示旧数据，请重新加载页面")
                body = json.dumps(result, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type","application/json; charset=utf-8")
                self.send_header("Cache-Control","no-store")
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            finally:
                self.server.last_use = time.monotonic()
                busy.release()

        def do_GET(self):
            if self.path.startswith(route+"thumb/") and self.headers.get("Host")==authority:
                rid=self.path[len(route+"thumb/"):]
                try:
                    body=images.thumbnail(rid)
                except Exception:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type","image/jpeg")
                self.send_header("Content-Length",str(len(body)))
                self.send_header("Cache-Control","private, max-age=300")
                self.send_header("Cross-Origin-Resource-Policy","same-origin")
                self.send_header("X-Content-Type-Options","nosniff")
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path != route or self.headers.get("Host") != authority:
                self.send_error(404)
                return
            self.server.last_use = time.monotonic()
            try:
                html, counts = render(live=True)
                print("WPS 读取成功，队员、技能、训练记录数量", counts, flush=True)
                status = 200
            except Exception:
                html = ('<!doctype html><meta charset="utf-8"><title>读取失败</title>'
                        '<h2>暂时无法读取 WPS 工作簿</h2>'
                        '<p>请检查网络、WPS 授权、工作簿权限和表头。</p><a href="./">重新读取</a>')
                status = 503
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1",0), Dashboard) as server:
        authority = f"127.0.0.1:{server.server_port}"
        url = f"http://{authority}{route}"
        print(url, flush=True)
        server.timeout = 5
        server.last_use = time.monotonic()
        if open_browser:
            webbrowser.open(url)
        while time.monotonic() - server.last_use < 3600:
            server.handle_request()


def build(open_browser):
    html,counts = render()
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=OUTPUT.parent,delete=False) as f:
        f.write(html)
    os.replace(f.name,OUTPUT)
    print(OUTPUT, counts)
    if open_browser:
        webbrowser.open(OUTPUT.as_uri())


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve",action="store_true")
    parser.add_argument("--open",action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve(args.open)
    else:
        build(args.open)
