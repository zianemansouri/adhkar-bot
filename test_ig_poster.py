"""Instagram auto-publish tests: mocked Graph, no real posting."""
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fb_app
from fb_app import PagePoster, TZ

IG = fb_app.IG_USER_ID
assert IG == "17841479728324172"

# Caption truncation keeps hashtags and the 2200 limit.
cap = fb_app.ig_caption("x" * 5000)
assert len(cap) <= 2200 and cap.endswith("#أذكار #ذكر #حديث"), len(cap)
assert fb_app.ig_caption("قصير").startswith("قصير")

# Happy path: container -> FINISHED -> publish, exact image_url.
calls = []


def ig_poster(path, payload):
    calls.append((path, payload))
    if path == f"{IG}/media":
        assert payload["image_url"] == (
            "https://adhkar-tr2t.onrender.com/ig-card/2026-12-22-17.jpg")
        assert payload["caption"].startswith("نص")
        return {"id": "CONTAINER1"}
    assert path == f"{IG}/media_publish"
    assert payload == {"creation_id": "CONTAINER1"}
    return {"id": "MEDIA1"}


def ig_getter(path, params):
    assert path == "CONTAINER1" and params == {"fields": "status_code"}
    return {"status_code": "FINISHED"}


mid = fb_app.publish_instagram("نص تجريبي", "2026-12-22-17",
                               poster=ig_poster, getter=ig_getter,
                               sleep=lambda s: None)
assert mid == "MEDIA1" and len(calls) == 2, calls

# Container IN_PROGRESS then FINISHED: one re-check, then publish.
states = iter(["IN_PROGRESS", "FINISHED"])
calls.clear()
mid = fb_app.publish_instagram(
    "نص", "2026-12-22-17", poster=ig_poster,
    getter=lambda p, pr: {"status_code": next(states)},
    sleep=lambda s: None)
assert mid == "MEDIA1"

# Container ERROR: never publishes.
calls.clear()
mid = fb_app.publish_instagram(
    "نص", "2026-12-22-17", poster=ig_poster,
    getter=lambda p, pr: {"status_code": "ERROR"}, sleep=lambda s: None)
assert mid is None
assert [p for p, _ in calls] == [f"{IG}/media"], calls

# Tick integration: FB post first, then IG same slot; dedupe covers both.
fb_calls, ig_calls = [], []


def fb_poster(path, payload):
    fb_calls.append((path, payload))
    return {"id": "fb1"}


def ig_poster2(path, payload):
    ig_calls.append((path, payload))
    return {"id": "C2"} if path.endswith("/media") else {"id": "M2"}


db = os.path.join(tempfile.mkdtemp(), "p.db")
poster = PagePoster(page_id="PAGE", token="t", poster=fb_poster,
                    db_path=db, ig_poster=ig_poster2,
                    ig_getter=lambda p, pr: {"status_code": "FINISHED"})
# publish_instagram sleep default is real; FINISHED first try, no sleep.
dt = datetime(2026, 12, 22, 17, 0, tzinfo=TZ)
kind = poster.tick(dt)
assert kind and fb_calls and ig_calls, (kind, fb_calls, ig_calls)
assert ig_calls[0][1]["image_url"].endswith("/ig-card/2026-12-22-17.jpg")
fb_text = fb_calls[0][1].get("message") or fb_calls[0][1].get("caption")
assert ig_calls[0][1]["caption"].startswith(fb_text[:100])
# Same slot again: nothing reposted to FB or IG.
n_fb, n_ig = len(fb_calls), len(ig_calls)
assert poster.tick(dt.replace(minute=30)) == []
assert len(fb_calls) == n_fb and len(ig_calls) == n_ig

# IG failure never breaks the FB tick.
def ig_boom(path, payload):
    raise RuntimeError("(#10) Application does not have permission")


poster2 = PagePoster(page_id="PAGE", token="t", poster=fb_poster,
                     db_path=os.path.join(tempfile.mkdtemp(), "p.db"),
                     ig_poster=ig_boom,
                     ig_getter=lambda p, pr: {"status_code": "FINISHED"})
assert poster2.tick(datetime(2026, 12, 22, 18, 0, tzinfo=TZ)) == ["evening"]

# Special slot caption is truncated to the IG limit.
kind, text, idx = fb_app.slot_content(datetime(2026, 12, 22, 6, tzinfo=TZ))
assert kind == "morning" and len(fb_app.ig_caption(text)) <= 2200

# Card rendering: real JPEG (Pillow) or embedded fallback, either valid.
data = fb_app.render_ig_card("سُبْحَانَ اللهِ وَبِحَمْدِهِ\n\n🔁 التكرار: 100 مرة")
assert data[:3] == b"\xff\xd8\xff" and len(data) > 5000, len(data)
open("/tmp/ig-card-test.jpg", "wb").write(data)

print("test_ig_poster ALL PASS")
