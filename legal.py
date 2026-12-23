SITE = "https://diproxxy-verse.onrender.com"
CONTACT_EMAIL = "support.diproxxyverse@gmail.com"
UPDATED = "December 14, 2026"

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:#07070f;color:#dfe3f5;font-family:system-ui,sans-serif;line-height:1.7;padding:24px 18px 50px}
main{max-width:720px;margin:0 auto}
.back{display:inline-block;color:#8b90ab;text-decoration:none;font-size:14px;margin-bottom:18px}
h1{font-size:26px;background:linear-gradient(90deg,#a78bfa,#38bdf8,#f0abfc);-webkit-background-clip:text;background-clip:text;color:transparent}
.up{color:#7d83a3;font-size:13px;margin:6px 0 22px}
h2{font-size:17px;margin:24px 0 6px;color:#fff}
p,li{font-size:15px;color:#b6bbd3;margin-top:8px}
ul{padding-left:20px}
a{color:#38bdf8}
.foot{margin-top:36px;text-align:center;font-size:13px}
.foot a{margin:0 8px;color:#8b90ab;text-decoration:none}
"""

LAYOUT = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#07070f">
<title>@@TITLE@@ - DIPROXXY VERSE</title>
<meta name="description" content="@@DESC@@">
<link rel="canonical" href="@@URL@@">
<link rel="icon" href="/logo.png">
<style>@@CSS@@</style></head><body><main>
<a class="back" href="/">&larr; DIPROXXY VERSE</a>
<h1>@@TITLE@@</h1>
<p class="up">Last updated: @@UPDATED@@</p>
@@BODY@@
<p class="foot"><a href="/privacy">Privacy</a><a href="/terms">Terms</a><a href="/dmca">DMCA</a></p>
</main></body></html>"""

PRIVACY = """
<h2>Overview</h2>
<p>DIPROXXY VERSE ("we", "the site") is a free tool that helps you save public videos, audio and cover images from a link. You do not need an account, and we do not ask for your name, phone number or email address.</p>
<h2>What we process</h2>
<p>The links you paste are sent to our server only to read the video information and to prepare your file. Prepared files are kept on the server for a short time (normally about 15 minutes) and are then deleted automatically.</p>
<h2>Server logs</h2>
<p>Our hosting provider may keep standard server logs, such as IP address, time and the requested address (which can include the link you submitted), for security and operation of the service.</p>
<h2>Data on your device</h2>
<p>Your download history is saved only in your own browser (local storage) on your device. It is never sent to us. You can remove it with the Clear button or by clearing your browser data.</p>
<h2>Cookies and tracking</h2>
<p>The site does not set its own cookies. If we add analytics or advertising in the future, we will update this page.</p>
<h2>Third parties</h2>
<p>We use a hosting provider to run the site. When you request a video, the platform that hosts it (for example a social media site) has its own privacy policy.</p>
<h2>Children</h2>
<p>This site is not directed to children under 13.</p>
<h2>Changes and contact</h2>
<p>We may update this policy from time to time. Questions? Email <a href="mailto:@@EMAIL@@">@@EMAIL@@</a>.</p>
"""

TERMS = """
<h2>1. Acceptance</h2>
<p>By using DIPROXXY VERSE you agree to these terms. If you do not agree, please do not use the site.</p>
<h2>2. The service</h2>
<p>The site lets you paste a link to a public video and save the video, its audio (MP3) or its cover image. We do not host, own or upload any of the videos.</p>
<h2>3. Your responsibility</h2>
<p>You may only download content that you own, that you have permission to download, or that is in the public domain or licensed for such use. You are responsible for following copyright law and the terms of the platform the content comes from.</p>
<h2>4. Not allowed</h2>
<ul>
<li>Using the site to infringe copyright or other rights.</li>
<li>Trying to bypass DRM, paywalls, private or login-only content.</li>
<li>Automated or mass requests, scraping, or attempts to harm or overload the service.</li>
</ul>
<h2>5. Content belongs to its owners</h2>
<p>All videos, audio and images belong to their respective owners. Downloading content does not give you any rights to it.</p>
<h2>6. Availability</h2>
<p>The service is free and provided without any guarantee that it will always be available or work with every website. We may change, limit or block access, or block specific links, at any time.</p>
<h2>7. No warranty</h2>
<p>The site is provided "as is", without warranties of any kind.</p>
<h2>8. Limitation of liability</h2>
<p>To the extent allowed by law, we are not liable for any loss or damage resulting from your use of the site or from content you download.</p>
<h2>9. Changes and contact</h2>
<p>We may update these terms from time to time. Questions? Email <a href="mailto:@@EMAIL@@">@@EMAIL@@</a>.</p>
"""

DMCA = """
<h2>How the site works</h2>
<p>DIPROXXY VERSE does not host or permanently store videos. When a user pastes a link, our server fetches the content from the third-party platform that hosts it and prepares a temporary file, which is deleted automatically shortly afterwards.</p>
<h2>Report a copyright concern</h2>
<p>If you are a copyright owner (or authorized to act for one) and believe the site is being used to copy your work without permission, please email <a href="mailto:@@EMAIL@@">@@EMAIL@@</a> with:</p>
<ul>
<li>A description of the copyrighted work.</li>
<li>The link (URL) of the content you are concerned about.</li>
<li>Your name and contact details.</li>
<li>A statement that you believe in good faith that the use is not authorized.</li>
<li>A statement that the information is accurate and that you are the owner or authorized to act for the owner.</li>
<li>Your signature (typed name is fine).</li>
</ul>
<h2>What we do</h2>
<p>We review each report and may block the specific link or domain from being processed by this site. Because the original content is hosted on another platform, you should also report it to that platform so it can be removed at the source.</p>
<h2>False reports</h2>
<p>Please make sure your report is accurate. Knowingly false claims may have legal consequences.</p>
"""

PAGES = {
    "privacy": ("Privacy Policy", "How DIPROXXY VERSE handles links, files and your data.", PRIVACY),
    "terms": ("Terms of Use", "The rules for using DIPROXXY VERSE.", TERMS),
    "dmca": ("DMCA and Copyright", "How to report a copyright concern to DIPROXXY VERSE.", DMCA),
}

def render(name):
    title, desc, body = PAGES[name]
    return (LAYOUT.replace("@@TITLE@@", title)
            .replace("@@DESC@@", desc)
            .replace("@@URL@@", SITE + "/" + name)
            .replace("@@CSS@@", CSS)
            .replace("@@UPDATED@@", UPDATED)
            .replace("@@BODY@@", body.replace("@@EMAIL@@", CONTACT_EMAIL)))
