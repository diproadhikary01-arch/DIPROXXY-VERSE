import os, time, uuid, threading, tempfile, shutil, urllib.request
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from starlette.background import BackgroundTask
import yt_dlp, imageio_ffmpeg

try:
    from legal import PAGES, render
except Exception:
    PAGES, render = {}, None

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
MAX_SIZE = 2 * 1024 * 1024 * 1024
MAX_JOBS = 2
JOBS = {}
LOCK = threading.Lock()
SITE = "https://diproxxy-verse.onrender.com"

app = FastAPI(title="DIPROXXY VERSE")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])

@app.get("/")
def home():
    return FileResponse("index.html")

@app.get("/logo.png")
def logo():
    if not os.path.exists("logo.png"):
        raise HTTPException(404, "Logo not found")
    return FileResponse("logo.png")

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

def get_info(url):
    with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True}) as ydl:
        return ydl.extract_info(url, download=False)

# Typical video bitrates (kbps) used only when the site gives no size info.
KBPS = {360: 500, 480: 900, 720: 1800, 1080: 3500, 1440: 8000, 2160: 16000}

def _fsize(f, dur):
    s = f.get("filesize") or f.get("filesize_approx")
    if s:
        return int(s)
    tbr = f.get("tbr") or ((f.get("vbr") or 0) + (f.get("abr") or 0))
    if not tbr and f.get("height"):
        h = f["height"]
        tbr = next((v for k, v in sorted(KBPS.items()) if h <= k), 16000)
    return int(tbr * 125 * dur) if tbr and dur else 0

def estimate_sizes(d):
    try:
        dur = d.get("duration") or 0
        fm = d.get("formats") or []
        vids = [f for f in fm if f.get("height") and f.get("vcodec") != "none"]
        auds = [f for f in fm if f.get("acodec") not in (None, "none")
                and f.get("vcodec") in (None, "none")]
        best_a = max(auds, key=lambda f: f.get("abr") or 0, default=None)
        a_size = _fsize(best_a, dur) if best_a else 0
        if not a_size and dur:
            a_size = int(128 * 125 * dur)
        out = {}
        for tier in (0, 2160, 1440, 1080, 720, 480, 360):
            cands = [f for f in vids if tier == 0 or f["height"] <= tier]
            if not cands:
                continue
            best = max(cands, key=lambda f: (f["height"], f.get("tbr") or 0))
            s = _fsize(best, dur)
            if s:
                has_audio = best.get("acodec") not in (None, "none")
                out[tier] = s + (0 if has_audio else a_size)
        return out
    except Exception:
        return {}

@app.get("/api/info")
def info(url: str):
    try:
        d = get_info(url)
        heights = sorted({f["height"] for f in (d.get("formats") or [])
                          if f.get("height") and f.get("vcodec") != "none"},
                         reverse=True)
        return {
            "title": d.get("title"),
            "thumbnail": d.get("thumbnail"),
            "duration": d.get("duration"),
            "uploader": d.get("uploader"),
            "max_height": heights[0] if heights else 0,
            "sizes": estimate_sizes(d),
        }
    except Exception:
        raise HTTPException(400, "Could not read this link")

def image_response(url):
    try:
        thumb = get_info(url).get("thumbnail")
        req = urllib.request.Request(thumb, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data, ctype = r.read(), r.headers.get_content_type()
        ext = {"image/png": "png", "image/webp": "webp"}.get(ctype, "jpg")
        return Response(data, media_type=ctype, headers={
            "Content-Disposition": f'attachment; filename="diproxxy-image.{ext}"'})
    except Exception:
        raise HTTPException(400, "No image found")

def make_opts(tmp, kind, quality):
    opts = {
        "quiet": True,
        "noplaylist": True,
        "ffmpeg_location": FFMPEG,
        "outtmpl": os.path.join(tmp, "%(title).60s.%(ext)s"),
        "max_filesize": MAX_SIZE,
    }
    if kind == "audio":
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
    files = [os.path.join(tmp, f) for f in os.listdir(tmp)]
    return max(files, key=os.path.getsize)

@app.get("/api/download")
def download(url: str, kind: str = "video", quality: int = 0):
    if kind == "image":
        return image_response(url)
    tmp = tempfile.mkdtemp()
    try:
        with yt_dlp.YoutubeDL(make_opts(tmp, kind, quality)) as ydl:
            ydl.extract_info(url, download=True)
        path = newest_file(tmp)
        return FileResponse(path, filename=os.path.basename(path),
                            background=BackgroundTask(shutil.rmtree, tmp, True))
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise HTTPException(400, "Download failed (file may be over 2GB)")

def cleanup():
    now = time.time()
    for jid, j in list(JOBS.items()):
        age = now - j["t"]
        if (j["status"] != "running" and age > 900) or age > 7200:
            shutil.rmtree(j["tmp"], ignore_errors=True)
            JOBS.pop(jid, None)

def run_job(jid, url, kind, quality):
    job = JOBS[jid]
    part = [0]

    def hook(d):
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
        if d["status"] == "started":
            job.update(stage="processing", percent=96, speed=None, eta=None)

    opts = make_opts(job["tmp"], kind, quality)
    opts["progress_hooks"] = [hook]
    opts["postprocessor_hooks"] = [pp]
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.extract_info(url, download=True)
        path = newest_file(job["tmp"])
        job.update(status="done", stage="ready", percent=100,
                   file=path, name=os.path.basename(path))
    except Exception:
        shutil.rmtree(job["tmp"], ignore_errors=True)
        job.update(status="error", error="Download failed")

@app.post("/api/start")
def start(url: str, kind: str = "video", quality: int = 0):
    with LOCK:
        cleanup()
        if sum(1 for j in JOBS.values() if j["status"] == "running") >= MAX_JOBS:
            raise HTTPException(429, "Server is busy, please try again in a minute")
        jid = uuid.uuid4().hex[:12]
        JOBS[jid] = {"status": "running", "stage": "fetching", "percent": 0,
                     "speed": None, "eta": None, "tmp": tempfile.mkdtemp(),
                     "t": time.time()}
    threading.Thread(target=run_job, args=(jid, url, kind, quality),
                     daemon=True).start()
    return {"id": jid}

@app.get("/api/progress/{jid}")
def progress(jid: str):
    j = JOBS.get(jid)
    if not j:
        raise HTTPException(404, "Job not found")
    return {k: j.get(k) for k in
            ("status", "stage", "percent", "speed", "eta", "name", "error")}

@app.get("/api/file/{jid}")
def get_file(jid: str):
    j = JOBS.get(jid)
    if not j or j["status"] != "done" or not os.path.exists(j["file"]):
        raise HTTPException(404, "File not ready")
    return FileResponse(j["file"], filename=j["name"])
