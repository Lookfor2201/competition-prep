"""Build a local, read-only dashboard from the shared WPS workbook."""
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
import sync_intake as s

OUTPUT = Path.cwd() / "学生训练看板.html"
TABLES = [
    ("队员名册", t.ROSTER_HEAD, [0,1,2,3,4,6,8,10,12,14,15]),
    ("技能评估", s.SKILLS+t.EXTRA+t.COUNT_COLUMNS, [0,1,2,3,10,14,15,16,18,19,20,21]),
    ("训练记录", t.LOG, [2,3,4,5,6,7,10,14,17]),
]


def render(live=False):
    tabs = {tab['sheetName']:tab for tab in s.sheets(s.BOOK)}
    tables = []
    for name,headers,cols in TABLES:
        data = s.rows(s.BOOK,tabs[name])
        if data[0][:len(headers)] != headers:
            raise RuntimeError(name+"表头已变化，请先核对字段")
        tables.append([[r[c] for c in cols] for r in data[1:] if r[cols[0]]])
    snapshot = dict(tables=tables, live=live, time=datetime.datetime.now(t.TZ).strftime("%Y-%m-%d %H:%M:%S"))
    template = (s.ROOT/"assets/dashboard.html").read_text(encoding="utf-8")
    payload = json.dumps(snapshot,ensure_ascii=False).replace("<",r"\u003c")
    return template.replace("__DATA__",payload), [len(x) for x in tables]


def serve(open_browser):
    route = "/" + secrets.token_urlsafe(24) + "/"

    class Dashboard(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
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
