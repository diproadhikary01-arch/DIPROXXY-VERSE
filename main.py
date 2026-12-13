import os, tempfile, shutil, urllib.request
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
import yt_dlp, imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
MAX_SIZE = 2 * 1024 * 1024 * 1024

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

def get_info(url):
    with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True}) as ydl:
        return ydl.extract_info(url, download=False)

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

@app.get("/api/download")
def download(url: str, kind: str = "video", quality: int = 0):
    if kind == "image":
        return image_response(url)
    tmp = tempfile.mkdtemp()
    opts = {
        "quiet": True,
        "noplaylist": True,
        "ffmpeg_location": FFMPEG,
        "outtmpl": os.path.join(tmp, "%(title).60s.%(ext)s"),
        "max_filesize": MAX_SIZE,
    }
    if kind == "audio":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio",
                                   "preferredcodec": "mp3",
                                   "preferredquality": "192"}]
    else:
        h = f"[height<={quality}]" if quality else ""
        opts["format"] = f"bv*{h}[ext=mp4]+ba[ext=m4a]/bv*{h}+ba/b{h}/b"
        opts["merge_output_format"] = "mp4"
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.extract_info(url, download=True)
        files = [os.path.join(tmp, f) for f in os.listdir(tmp)]
        path = max(files, key=os.path.getsize)
        return FileResponse(path, filename=os.path.basename(path),
                            background=BackgroundTask(shutil.rmtree, tmp, True))
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise HTTPException(400, "Download failed (file may be over 2GB)")
