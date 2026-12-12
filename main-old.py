"""Unified Adhkar service: Telegram bot + Facebook Messenger/Page in ONE
Render free web service, so a single keep-alive covers both and the
750 free instance-hours/month are spent once, not twice.

Routes:
  GET  / , /health   -> health (keep-alive target)
  GET  /webhook      -> Meta verification (fb_app)
  POST /webhook      -> Messenger events (fb_app)

Env: BOT_TOKEN (Telegram) + PAGE_ACCESS_TOKEN, VERIFY_TOKEN, APP_SECRET,
PAGE_ID, AUTO_POST=1 (Facebook). No secrets in code.
Start command on Render: python main.py
"""
import os
import threading
from http.server import ThreadingHTTPServer
import urllib.parse

import fb_app
import tg_app


class Handler(fb_app.Handler):
    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/health"):
            self._reply(200, "أذكار | Adhkar unified (Telegram + Facebook) OK")
        else:
            super().do_GET()


def start_server():
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"unified adhkar listening on {port}", flush=True)
    return server


def main():
    token = os.environ.get("BOT_TOKEN", "")
    if not token:
        raise SystemExit("BOT_TOKEN env var is required")
    try:
        extracted = tg_app.ensure_assets()
        if extracted:
            print(f"extracted {extracted} embedded asset(s)", flush=True)
    except Exception as e:
        print("asset extraction failed:", type(e).__name__, flush=True)
    if fb_app.AUTO_POST and fb_app.PAGE_ID and fb_app.PAGE_ACCESS_TOKEN:
        threading.Thread(target=fb_app.PagePoster().run_forever,
                         daemon=True).start()
        print("facebook page auto-poster on", flush=True)
    else:
        print("facebook auto-poster off (AUTO_POST/PAGE_ID/token missing)",
              flush=True)
    start_server()
    tg_app.Bot(token).run()  # blocks: Telegram polling + scheduler


if __name__ == "__main__":
    main()
