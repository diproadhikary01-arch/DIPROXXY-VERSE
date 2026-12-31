import os, re, time, uuid, base64, threading, tempfile, shutil, urllib.request
import socket, ipaddress, gzip, subprocess
import urllib.error
from urllib.parse import urlparse
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from starlette.background import BackgroundTask
from fastapi.responses import StreamingResponse
from urllib.parse import quote
from yt_dlp.networking import Request as YdlRequest
import yt_dlp, imageio_ffmpeg, segno
from io import BytesIO

try:
    from legal import PAGES, render
except Exception:
    PAGES, render = {}, None

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
MAX_SIZE = 600 * 1024 * 1024
MAX_JOBS = 2
JOBS = {}
LOCK = threading.Lock()
SITE = "https://diproxxy-verse.onrender.com"

# ---------------------------------------------------------------------------
# Optional settings (all set in the Render dashboard, nothing is stored in git)
#   YTDLP_COOKIES_B64 / YTDLP_COOKIES : a cookies.txt (Netscape format) of a
#                                        throw-away account
#   (or) a Render "Secret File" named cookies.txt  -> /etc/secrets/cookies.txt
#   PROXY_URL : e.g. http://user:pass@host:port  (a residential proxy)
# ---------------------------------------------------------------------------
def _load_cookies():
    raw = os.environ.get("YTDLP_COOKIES", "").strip()
    b64 = os.environ.get("YTDLP_COOKIES_B64", "").strip()
    if b64:
        try:
            raw = base64.b64decode(b64).decode("utf-8", "ignore").strip()
        except Exception:
            raw = ""
    if raw:
        path = os.path.join(tempfile.gettempdir(), "dv_cookies_src.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(raw + "\n")
        return path
    if os.path.exists("/etc/secrets/cookies.txt"):
        return "/etc/secrets/cookies.txt"
    return None

COOKIES_SRC = _load_cookies()
PROXY = os.environ.get("PROXY_URL", "").strip() or None

PLATFORMS = {
    "instagram.com": "Instagram", "youtube.com": "YouTube", "youtu.be": "YouTube",
    "facebook.com": "Facebook", "fb.watch": "Facebook", "tiktok.com": "TikTok",
    "x.com": "X", "twitter.com": "X", "reddit.com": "Reddit", "vimeo.com": "Vimeo",
}
FB_UA = "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uagent.php)"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

# Browser impersonation (needs curl-cffi). If it is not installed, we simply skip it.
try:
    import curl_cffi  # noqa: F401
    from yt_dlp.networking.impersonate import ImpersonateTarget
    IMPERSONATE = ImpersonateTarget.from_str("chrome")
except Exception:
    IMPERSONATE = None

app = FastAPI(title="DIPROXXY VERSE")
with open("index.html", "rb") as _f:
    PAGE_GZ = gzip.compress(_f.read())
INFO_CACHE = {}          # url -> (time, info), so the same link is not read twice
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])

@app.api_route("/", methods=["GET", "HEAD"])
def home(request: Request):
    # send the page compressed: much smaller, so it opens faster on mobile data
    if "gzip" not in request.headers.get("accept-encoding", ""):
        return FileResponse("index.html")
    return Response(PAGE_GZ, media_type="text/html; charset=utf-8",
                    headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding",
                             "Cache-Control": "no-cache"})

@app.get("/logo.png")
def logo():
    if not os.path.exists("logo.png"):
        raise HTTPException(404, "Logo not found")
    return FileResponse("logo.png", headers={"Cache-Control": "public, max-age=604800"})

def _legal(name):
    def view():
        return HTMLResponse(render(name))
    return view

for _n in PAGES:
    app.add_api_route("/" + _n, _legal(_n), methods=["GET"],
                      response_class=HTMLResponse, include_in_schema=False)

@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /api/\n"
        "\n"
        f"Sitemap: {SITE}/sitemap.xml\n"
    )

@app.get("/sitemap.xml")
def sitemap():
    urls = ["/", "/privacy", "/terms", "/dmca"]
    items = "".join(
        f"  <url><loc>{SITE}{u}</loc><lastmod>2026-12-14</lastmod></url>\n"
        for u in urls
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + items +
        '</urlset>'
    )
    return Response(content=xml, media_type="application/xml")

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def platform(url):
    host = (urlparse(url).hostname or "").lower()
    for k, v in PLATFORMS.items():
        if host == k or host.endswith("." + k):
            return v
    return None

def is_public_url(url):
    """True only for http(s) links that point to a public internet address."""
    try:
        p = urlparse(url)
        if p.scheme not in ("http", "https") or not p.hostname:
            return False
        found = socket.getaddrinfo(p.hostname, p.port or 443, proto=socket.IPPROTO_TCP)
        return all(ipaddress.ip_address(a[4][0].split("%")[0]).is_global for a in found)
    except (ValueError, OSError):
        return False

def fix_url(url):
    """Turn TikTok short links into the full link, and /photo/ into /video/,
    because yt-dlp does not know /photo/ links."""
    try:
        p = urlparse(url)
        if p.scheme not in ("http", "https") or platform(url) != "TikTok":
            return url
        final = url
        if p.hostname in ("vt.tiktok.com", "vm.tiktok.com") or p.path.startswith("/t/"):
            req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    final = r.geturl()
            except urllib.error.HTTPError as e:
                final = e.geturl()
        f = urlparse(final)
        # if the redirect did not reach a post page, keep the old link
        if platform(final) != "TikTok" or not (
                "/video/" in f.path or "/photo/" in f.path):
            print("[tiktok] no post page: " + final[:200], flush=True)
            return url
        print("[tiktok] " + f.path, flush=True)
        return f._replace(path=f.path.replace("/photo/", "/video/"),
                          query="", fragment="").geturl()
    except Exception as e:
        print("[tiktok] " + str(e)[:200], flush=True)
        return url

def check_url(url):
    """Stop bad links, and give back the fixed link."""
    url = fix_url(url)
    if not is_public_url(url):
        raise HTTPException(400, detail={"code": "unsupported",
                                         "msg": "This link is not supported."})
    return url

def profiles(url):
    """Ways to ask for the same link. Instagram gets a second try that
    looks like a link-preview crawler, then (for Instagram and TikTok) a
    try that impersonates a real Chrome browser."""
    p = [{}]
    if platform(url) == "Instagram":
        p.append({"http_headers": {"User-Agent": FB_UA}})
    if IMPERSONATE and platform(url) in ("Instagram", "TikTok"):
        p.append({"impersonate": IMPERSONATE})
    # Share / short links of known sites (facebook.com/share/..., fb.watch) only
    # redirect to the real video, and following that needs the "generic" extractor.
    # l.facebook.com can point anywhere, so it is left out.
    host = (urlparse(url).hostname or "").lower()
    if platform(url) and host not in ("l.facebook.com", "lm.facebook.com"):
        for prof in p:
            prof["allowed_extractors"] = ["default"]
    return p

def base_opts(tmp):
    o = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "concurrent_fragment_downloads": 4,
        # no "generic" extractor: it would fetch any address a visitor types in
        "allowed_extractors": ["default", "-generic"],
        "js_runtimes": {"deno": {}, "node": {}},
    }
    if PROXY:
        o["proxy"] = PROXY
    if COOKIES_SRC:
        dst = os.path.join(tmp, ".dv_cookies.txt")
        try:
            shutil.copyfile(COOKIES_SRC, dst)
            o["cookiefile"] = dst
        except Exception:
            pass
    return o

def classify(msg):
    m = msg.lower()
    if "no file produced" in m:
        return "toobig"
    if "empty gif" in m:
        return "gif"
    if "unsupported url" in m or "no suitable extractor" in m:
        return "unsupported"
    if any(k in m for k in ("failed to resolve", "timed out", "timeout",
                            "connection reset", "connection refused",
                            "failed to establish", "temporary failure")):
        return "network"
    if any(k in m for k in ("sign in to confirm", "not a bot", "login required",
                            "log in", "rate-limit", "rate limit", "cookies",
                            "empty media response", "checkpoint", "http error 429",
                            "http error 403", "http error 400", "http error 401")):
        return "blocked"
    if any(k in m for k in ("private", "unavailable", "has been removed", "deleted",
                            "not available", "members-only", "age-restricted",
                            "confirm your age", "http error 404")):
        return "private"
    return "unknown"

def explain(url, err):
    msg = re.sub(r"\s+", " ", str(err))
    code = classify(msg)
    if code == "unknown" and platform(url) == "YouTube":
        code = "blocked"
    host = urlparse(url).hostname
    print("[err] " + code + " host=" + str(host) + " :: " + msg[:240], flush=True)
    plat = platform(url)

    if plat == "YouTube":
        blocked_msg = ("YouTube blocks our free server, so YouTube links often "
                       "do not work here. Facebook, TikTok, X and Vimeo links "
                       "work better.")
    else:
        blocked_msg = ((plat or "This site") + " is blocking our server for this link. "
                       "Please try another video or try again later.")

    texts = {
        "blocked": blocked_msg,
        "private": "This video is private, removed, or needs a login.",
        "unsupported": "This link is not supported.",
        "toobig": "No file was made. The video may be too large: try a lower quality.",
        "gif": "Could not make the GIF. Choose an earlier start second.",
        "network": "Network problem. Please try again.",
        "unknown": "Could not read this link. Make sure it is a public video.",
    }
    return code, texts[code]

RAW_CACHE = {}          # url -> (time, profile, full info) for instant downloads

def get_info(url):
    hit = RAW_CACHE.get(url)
    if hit and time.time() - hit[0] < 300:
        return hit[2]
    last = None
    for prof in profiles(url):
        with tempfile.TemporaryDirectory() as td:
            opts = base_opts(td)
            opts.update(prof)
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    d = ydl.extract_info(url, download=False)
                if len(RAW_CACHE) >= 20:
                    RAW_CACHE.clear()
                RAW_CACHE[url] = (time.time(), prof, d)
                return d
            except Exception as e:
                last = e
    raise last

@app.get("/api/diag")
def diag():
    return {
        "yt_dlp": yt_dlp.version.__version__,
        "deno": bool(shutil.which("deno")),
        "node": bool(shutil.which("node")),
        "cookies": bool(COOKIES_SRC),
        "proxy": bool(PROXY),
        "impersonate": bool(IMPERSONATE),
    }

@app.get("/api/info")
def info(url: str):
    url = check_url(url)
    hit = INFO_CACHE.get(url)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    try:
        d = get_info(url)
    except Exception as e:
        code, msg = explain(url, e)
        raise HTTPException(400, detail={"code": code, "msg": msg})
    heights = sorted({f["height"] for f in (d.get("formats") or [])
                      if f.get("height") and f.get("vcodec") != "none"},
                     reverse=True)
    out = {
        "title": d.get("title"),
        "thumbnail": d.get("thumbnail"),
        "duration": d.get("duration"),
        "uploader": d.get("uploader"),
        "max_height": heights[0] if heights else 0,
    }
    if len(INFO_CACHE) >= 100:
        INFO_CACHE.clear()
    INFO_CACHE[url] = (time.time(), out)
    return out

def image_response(url):
    try:
        thumb = get_info(url).get("thumbnail")
        if not is_public_url(thumb or ""):
            raise Exception("unsupported url")
        req = urllib.request.Request(thumb, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data, ctype = r.read(), r.headers.get_content_type()
        ext = {"image/png": "png", "image/webp": "webp"}.get(ctype, "jpg")
        return Response(data, media_type=ctype, headers={
            "Content-Disposition": f'attachment; filename="diproxxy-image.{ext}"'})
    except Exception as e:
        _, msg = explain(url, e)
        raise HTTPException(400, msg)

def make_opts(tmp, kind, quality):
    opts = base_opts(tmp)
    opts.update({
        "ffmpeg_location": FFMPEG,
        "outtmpl": os.path.join(tmp, "%(title).60s.%(ext)s"),
        "max_filesize": MAX_SIZE,
    })
    if kind == "gif":
        opts["format"] = "bv*[height<=480]/b[height<=480]/wv*/w"
        opts["max_filesize"] = 100 * 1024 * 1024
    elif kind == "audio":
        codec = "m4a" if quality == 1 else "mp3"
        kbps = quality if quality in (128, 192, 256, 320) else (256 if quality == 1 else 192)
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio",
                                   "preferredcodec": codec,
                                   "preferredquality": str(kbps)}]
    else:
        h = f"[height<={quality}]" if quality else ""
        opts["format"] = f"bv*{h}[ext=mp4]+ba[ext=m4a]/bv*{h}+ba/b{h}/b"
        opts["merge_output_format"] = "mp4"
    return opts

def newest_file(tmp):
    files = [os.path.join(tmp, f) for f in os.listdir(tmp) if not f.startswith(".")]
    if not files:
        raise Exception("no file produced")
    return max(files, key=os.path.getsize)

def make_gif(src, start, length):
    """Cut a short part of the video and turn it into a GIF."""
    out = os.path.splitext(src)[0] + "-clip.gif"
    vf = ("fps=10,scale=360:-2:flags=lanczos,split[a][b];"
          "[a]palettegen[p];[b][p]paletteuse")
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", str(start),
                    "-t", str(length), "-i", src, "-vf", vf, "-loop", "0", out],
                   check=True, timeout=180)
    if os.path.getsize(out) < 100:
        raise Exception("empty gif")
    os.remove(src)
    return out

def clear_dir(tmp):
    for f in os.listdir(tmp):
        if f.startswith("."):
            continue
        p = os.path.join(tmp, f)
        try:
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        except Exception:
            pass

def pick_ready(d, quality):
    """A format that already has picture and sound in one mp4 file, so it can be
    passed straight to the phone. None when the normal (slower) way is needed."""
    formats = d.get("formats") or [d]
    ready = [f for f in formats
             if f.get("url") and f.get("protocol") in ("http", "https")
             and f.get("ext") == "mp4"
             and f.get("vcodec") != "none" and f.get("acodec") != "none"]
    if not ready:
        return None
    top = max((f.get("height") or 0 for f in formats if f.get("vcodec") != "none"),
              default=0)
    want = min(quality or 720, top or quality or 720)
    good = [f for f in ready if (f.get("height") or 0) >= want
            and (not quality or f["height"] <= quality)]
    if good:
        return max(good, key=lambda f: f.get("height") or 0)
    # some sites do not tell the size: then only "Best" can be served this way
    if not quality and not any(f.get("height") for f in ready):
        return ready[-1]
    return None

@app.get("/api/fast")
def fast(url: str, quality: int = 0, check: int = 0):
    url = check_url(url)
    try:
        d = get_info(url)
        f = pick_ready(d, quality)
        if f and (f.get("filesize") or 0) > MAX_SIZE:
            f = None
        if not f or not is_public_url(f["url"]):
            raise Exception("no ready file")
        prof = RAW_CACHE.get(url, (0, {}, None))[1]
        opts = base_opts(tempfile.gettempdir())
        opts.pop("cookiefile", None)
        opts.update(prof)
        headers = dict(f.get("http_headers") or d.get("http_headers") or {})
        if f.get("cookies"):
            headers["Cookie"] = "; ".join(
                p.strip() for p in f["cookies"].split(";")
                if p.split("=")[0].strip().lower() not in
                ("domain", "path", "expires", "secure", "max-age", ""))
        ydl = yt_dlp.YoutubeDL(opts)
        src = ydl.urlopen(YdlRequest(f["url"], headers=headers))
        if check:
            # really open the video before saying yes, otherwise the browser
            # would save the error message as "fast.json"
            src.close()
            ydl.close()
            return {"ok": True}
    except Exception as e:
        if check:
            return {"ok": False}
        _, msg = explain(url, e)
        raise HTTPException(400, msg)

    def chunks():
        sent = 0
        try:
            while sent <= MAX_SIZE:
                part = src.read(256 * 1024)
                if not part:
                    break
                sent += len(part)
                yield part
        finally:
            src.close()
            ydl.close()

    name = re.sub(r'[\\/:*?"<>|\r\n]+', " ", d.get("title") or "video")[:60].strip() or "video"
    out = {"Content-Disposition":
           f"attachment; filename=\"video.mp4\"; filename*=UTF-8''{quote(name)}.mp4"}
    size = src.headers.get("Content-Length")
    if size:
        out["Content-Length"] = size
    return StreamingResponse(chunks(), media_type="video/mp4", headers=out)

@app.get("/api/download")
def download(url: str, kind: str = "video", quality: int = 0):
    url = check_url(url)
    if kind == "image":
        return image_response(url)
    if kind == "gif":
        raise HTTPException(400, "Use the website to make this.")
    tmp = tempfile.mkdtemp()
    last = None
    try:
        for prof in profiles(url):
            try:
                opts = make_opts(tmp, kind, quality)
                opts.update(prof)
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.extract_info(url, download=True)
                path = newest_file(tmp)
                return FileResponse(path, filename=os.path.basename(path),
                                    background=BackgroundTask(shutil.rmtree, tmp, True))
            except Exception as e:
                last = e
                clear_dir(tmp)
        raise last
    except Exception as e:
        shutil.rmtree(tmp, ignore_errors=True)
        _, msg = explain(url, e)
        raise HTTPException(400, msg)

def cleanup():
    now = time.time()
    for jid, j in list(JOBS.items()):
        age = now - j["t"]
        if (j["status"] != "running" and age > 900) or age > 7200:
            shutil.rmtree(j["tmp"], ignore_errors=True)
            JOBS.pop(jid, None)

def janitor():
    while True:
        time.sleep(60)
        with LOCK:
            cleanup()

threading.Thread(target=janitor, daemon=True).start()

def run_job(jid, url, kind, quality, start=0, length=5):
    job = JOBS[jid]
    part = [0]

    def hook(d):
        if job.get("cancel"):
            raise Exception("cancelled")
        if d["status"] == "finished":
            part[0] += 1
            return
        if d["status"] != "downloading":
            return
        info = d.get("info_dict") or {}
        fmts = info.get("requested_formats") or [info]
        sizes = [(f.get("filesize") or f.get("filesize_approx") or 0) for f in fmts]
        n = len(fmts)
        i = min(part[0], n - 1)
        cur_total = d.get("total_bytes") or d.get("total_bytes_estimate") or sizes[i] or 0
        frac = min((d.get("downloaded_bytes") or 0) / cur_total, 1) if cur_total else 0
        if all(sizes):
            overall = (sum(sizes[:i]) + frac * sizes[i]) / sum(sizes)
        else:
            overall = (i + frac) / n
        job.update(stage="downloading", percent=round(min(overall, 0.95) * 100, 1),
                   speed=d.get("speed"), eta=d.get("eta"))

    def pp(d):
        if d["status"] == "started" and not job.get("cancel"):
            job.update(stage="processing", percent=96, speed=None, eta=None)

    last = None
    for prof in profiles(url):
        if job.get("cancel"):
            break
        part[0] = 0
        opts = make_opts(job["tmp"], kind, quality)
        opts.update(prof)
        opts["progress_hooks"] = [hook]
        opts["postprocessor_hooks"] = [pp]
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.extract_info(url, download=True)
            if job.get("cancel"):
                shutil.rmtree(job["tmp"], ignore_errors=True)
                return
            path = newest_file(job["tmp"])
            if kind == "gif":
                job.update(stage="processing", percent=96, speed=None, eta=None)
                path = make_gif(path, start, length)
                if job.get("cancel"):
                    shutil.rmtree(job["tmp"], ignore_errors=True)
                    return
            job.update(status="done", stage="ready", percent=100, t=time.time(),
                       file=path, name=os.path.basename(path))
            return
        except Exception as e:
            last = e
            if job.get("cancel"):
                break
            clear_dir(job["tmp"])

    shutil.rmtree(job["tmp"], ignore_errors=True)
    if not job.get("cancel"):
        code, msg = explain(url, last or Exception("unknown"))
        job.update(status="error", error="Download failed", code=code, msg=msg)

@app.post("/api/start")
def start(url: str, kind: str = "video", quality: int = 0,
          start: int = 0, length: int = 5):
    url = check_url(url)
    with LOCK:
        cleanup()
        if sum(1 for j in JOBS.values() if j["status"] == "running") >= MAX_JOBS:
            raise HTTPException(429, "Server is busy, please try again in a minute")
        jid = uuid.uuid4().hex[:12]
        JOBS[jid] = {"status": "running", "stage": "fetching", "percent": 0,
                     "speed": None, "eta": None, "tmp": tempfile.mkdtemp(),
                     "t": time.time()}
    threading.Thread(target=run_job, args=(jid, url, kind, quality,
                                           max(0, start), min(10, max(1, length))),
                     daemon=True).start()
    return {"id": jid}

@app.post("/api/cancel/{jid}")
def cancel(jid: str):
    j = JOBS.get(jid)
    if j and j["status"] == "running":
        j["cancel"] = True
        j["status"] = "cancelled"
    return {"ok": True}

@app.get("/api/progress/{jid}")
def progress(jid: str):
    j = JOBS.get(jid)
    if not j:
        raise HTTPException(404, "Job not found")
    return {k: j.get(k) for k in
            ("status", "stage", "percent", "speed", "eta", "name", "error", "code", "msg")}

@app.get("/api/qr/{jid}")
def qr(jid: str):
    """QR code of the file link, to open it on another phone."""
    j = JOBS.get(jid)
    if not j or j["status"] != "done":
        raise HTTPException(404, "File not ready")
    buf = BytesIO()
    segno.make(f"{SITE}/api/file/{jid}", error="m").save(buf, kind="svg", scale=6, border=4,
                                                         dark="#000", light="#fff")
    return Response(buf.getvalue(), media_type="image/svg+xml")

@app.get("/api/file/{jid}")
def get_file(jid: str):
    j = JOBS.get(jid)
    if not j or j["status"] != "done" or not os.path.exists(j["file"]):
        raise HTTPException(404, "File not ready")
    return FileResponse(j["file"], filename=j["name"])
