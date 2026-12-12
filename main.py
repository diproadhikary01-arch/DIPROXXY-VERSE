import os, tempfile, shutil
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
import yt_dlp

app = FastAPI(title="DIPROXXY VERSE")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {"status": "DIPROXXY VERSE is running"}

@app.get("/api/info")
def info(url: str):
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True}) as ydl:
            d = ydl.extract_info(url, download=False)
        return {
            "title": d.get("title"),
            "thumbnail": d.get("thumbnail"),
            "duration": d.get("duration"),
            "uploader": d.get("uploader"),
        }
    except Exception:
        raise HTTPException(400, "Ei link theke video pawa gelo na")

@app.get("/api/download")
def download(url: str):
    tmp = tempfile.mkdtemp()
    opts = {
        "quiet": True,
        "noplaylist": True,
        "format": "best[ext=mp4]/best",
        "outtmpl": os.path.join(tmp, "%(title).60s.%(ext)s"),
        "max_filesize": 600 * 1024 * 1024,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            d = ydl.extract_info(url, download=True)
            path = ydl.prepare_filename(d)
        if not os.path.exists(path):
            raise Exception("file nai")
        return FileResponse(
            path,
            filename=os.path.basename(path),
            background=BackgroundTask(shutil.rmtree, tmp, True),
        )
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise HTTPException(400, "Download hoy nai (video 600MB er beshi hote pare)")
