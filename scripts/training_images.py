"""Read only the first image of a WPS training answer, on demand."""
import base64
import io
import re
import threading
import time
import urllib.parse
import urllib.request
from functools import lru_cache
import training as t

LIMIT = 10 * 1024 * 1024
_lock = threading.Lock()
_cells = {}
_until = 0


class DirectOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url, signed=False):
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.port not in (443,None):
        raise ValueError("图片地址无效")
    if not u.hostname.endswith((".wps.cn",".kdocs.cn",".wpscdn.cn",".kingsoft.com")):
        if not signed or not u.hostname.endswith((".myqcloud.com",".aliyuncs.com",".ksyuncs.com")):
            raise ValueError("非 WPS 图片地址")
    with urllib.request.build_opener(DirectOnly).open(url,timeout=10) as res:
        raw=res.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise ValueError("图片超过 10 MB")
    return raw


def source_bytes(cell):
    pic=cell.get("picData","")
    if isinstance(pic,str) and pic:
        if pic.startswith("https://"):
            return download(pic)
        if len(pic)<LIMIT*2:
            try:
                raw=base64.b64decode(pic.split(",")[-1],validate=True)
                if raw.startswith((b"\x89PNG",b"\xff\xd8",b"RIFF",b"GIF8",b"BM")):
                    return raw
            except ValueError:
                pass
    for field in ("hyperlink","hyperLink","originalCellValue","cellText","fmlaText"):
        value=cell.get(field,"")
        if isinstance(value,dict):
            value=value.get("url","")
        match=re.search(r'https://[^\s<>"，、]+',str(value))
        if match:
            return download(match[0])
    key=cell.get("sourceKey") or cell.get("object_id") or cell.get("sha1") or pic
    if not isinstance(key,str) or not re.fullmatch(r"[\w./+:-]{1,300}",key):
        raise ValueError("无可用图片")
    info=t.s.api("drive download-attachment",url=t.SRC,attachment_id=key)["data"]
    return download(info["download_url"],signed=True)


def shrink(raw):
    from PIL import Image,ImageOps
    with Image.open(io.BytesIO(raw),formats=["JPEG","PNG","WEBP","GIF","BMP"]) as im:
        if im.width*im.height>24000000:
            raise ValueError("图片尺寸过大")
        im.thumbnail((192,192))
        out=io.BytesIO()
        ImageOps.exif_transpose(im).convert("RGB").save(out,"JPEG",quality=76)
        return out.getvalue()


@lru_cache(maxsize=64)
def _cached(rid):
    return shrink(source_bytes(_cells[rid]))


def invalidate():
    global _until
    with _lock:
        _until=0
        _cached.cache_clear()


def thumbnail(rid):
    global _cells,_until
    if not re.fullmatch("TR-[a-f0-9]{20}",rid):
        raise ValueError("无效记录")
    with _lock:
        if time.monotonic()>=_until:
            fresh={}
            for _ in t.read_source(fresh):
                pass
            _cells=fresh
            _cached.cache_clear()
            _until=time.monotonic()+600
        return _cached(rid)
