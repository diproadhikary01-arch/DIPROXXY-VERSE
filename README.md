<div align="center">

# DIPROXXY VERSE

**Fast & free video downloader.**
Paste a link and download videos from popular social media platforms.

[Live Website](https://diproxxy-verse.onrender.com)

</div>

---

## About

DIPROXXY VERSE is a simple, fast and mobile-friendly web app that lets you download videos, audio and cover images from a link. No sign-up, no ads, no clutter. Just paste, pick a format and download.

The interface is built for phones first, with a smooth animated background, a glowing logo and one-tap paste.

## Features

- **Paste and go:** one-tap Paste button reads your clipboard
- **4 download types:** Video, MP3 audio, Image (cover or thumbnail) and GIF (up to 10 seconds)
- **Quality options:** Best, 4K, 2K, 1080p, 720p, 480p and 360p (only the qualities the video really has are shown)
- **WhatsApp Status clips:** cuts the first 3 minutes of a video into 30 second parts
- **Video preview:** thumbnail, title, uploader and duration before you download
- **Large files:** supports downloads up to 600 MB
- **Mobile friendly:** responsive design with safe-area support
- **Premium animated UI:** flowing gradient logo, parallax star field and shooting stars, tuned to stay smooth on phones
- **No storage:** temporary files are deleted from the server automatically after a short time

## Supported Platforms

Powered by [yt-dlp](https://github.com/yt-dlp/yt-dlp), which supports 1000+ sites, including:

| | | | |
|---|---|---|---|
| Facebook | Instagram | TikTok | X (Twitter) |
| Reddit | Vimeo | and many more | |

> Support depends on each platform and can change at any time. Private, login-only and DRM-protected videos are not supported.

## Tech Stack

| Part | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| Downloader | yt-dlp |
| Audio/Video processing | FFmpeg (via imageio-ffmpeg) |
| Frontend | HTML, CSS, vanilla JavaScript (Canvas animation) |
| Hosting | Render |

## Project Structure

```
DIPROXXY-VERSE/
├── main.py            # FastAPI backend (API + serves the website)
├── index.html         # Frontend (UI, animations, logic)
├── legal.py           # Privacy, Terms and DMCA pages
├── logo.png           # Site logo
├── requirements.txt   # Python dependencies
└── README.md
```

## API

| Endpoint | Description |
|---|---|
| `GET /` | Serves the website |
| `GET /api/info?url=VIDEO_LINK` | Returns title, thumbnail, duration, uploader and max video height |
| `GET /api/download?url=VIDEO_LINK&kind=video&quality=1080` | Downloads the file |

**Download parameters**

| Parameter | Values | Default |
|---|---|---|
| `url` | Video link | required |
| `kind` | `video`, `audio` (MP3), `image` (GIF is made from the website) | `video` |
| `quality` | `0` (best), `2160`, `1440`, `1080`, `720`, `480`, `360` | `0` |

## Run Locally

```bash
# 1. Clone the repository
git clone https://github.com/diproadhikary01-arch/DIPROXXY-VERSE.git
cd DIPROXXY-VERSE

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the server
uvicorn main:app --reload
```

Then open `http://127.0.0.1:8000` in your browser.

## Deploy on Render

1. Push this repository to GitHub.
2. On [Render](https://render.com), create a **New → Web Service** and select this repository.
3. Use these settings:
   - **Language:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** Free (or higher for faster, larger downloads)
4. Click **Deploy**. Every new commit redeploys automatically.

## Known Limitations

- The free Render plan sleeps after inactivity, so the first load can take 30 to 60 seconds.
- 2K and 4K downloads can be slow or fail on low-memory servers. A paid plan works much better.
- Some platforms (such as Instagram) may block server IP addresses at times.
- The Image option saves the video's cover image, not photos from image-only posts.
- Maximum file size is 600 MB.

## Disclaimer

This tool is for downloading your own content and publicly available videos for personal use. Please respect copyright laws, creators' rights and each platform's terms of service. The developers are not responsible for misuse.

## Roadmap

- [ ] Playlist support
- [x] Download history
- [ ] Dark / light theme switch
- [ ] More languages (Bangla, Hindi)
- [ ] Installable PWA (Add to Home Screen)

---

<div align="center">

© DIPROXXY VERSE

</div>
