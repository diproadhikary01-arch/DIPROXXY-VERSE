"""TikTok short links (vt./vm./t/) ke full link e niye jay,
ar /photo/ link ke /video/ banay, karon yt-dlp /photo/ link chene na."""
import urllib.error
import urllib.request
from urllib.parse import parse_qsl, urlencode, urlparse

from starlette.concurrency import run_in_threadpool

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")


def _is_tiktok(host):
    return host == "tiktok.com" or host.endswith(".tiktok.com")


def fix_url(url):
    try:
        p = urlparse(url)
        host = (p.hostname or "").lower()
        if p.scheme not in ("http", "https") or not _is_tiktok(host):
            return url
        final = url
        if host in ("vt.tiktok.com", "vm.tiktok.com") or p.path.startswith("/t/"):
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    final = r.geturl()
            except urllib.error.HTTPError as e:
                final = e.geturl()
        f = urlparse(final)
        # redirect jodi video/photo page e na jay, ager link tai thakbe
        if not _is_tiktok((f.hostname or "").lower()) or not (
                "/video/" in f.path or "/photo/" in f.path):
            print("[tiktok] no post page: " + final[:200], flush=True)
            return url
        print("[tiktok] " + f.path, flush=True)
        return f._replace(path=f.path.replace("/photo/", "/video/"),
                          query="", fragment="").geturl()
    except Exception as e:
        print("[tiktok] " + str(e)[:200], flush=True)
        return url


def install(app):
    @app.middleware("http")
    async def tiktok_links(request, call_next):
        if request.url.path.startswith("/api/"):
            q = parse_qsl(request.scope["query_string"].decode("latin-1"),
                          keep_blank_values=True)
            url = dict(q).get("url")
            if url and "tiktok.com" in url:
                new = await run_in_threadpool(fix_url, url)
                q = [(k, new if k == "url" else v) for k, v in q]
                request.scope["query_string"] = urlencode(q).encode("latin-1")
        return await call_next(request)
