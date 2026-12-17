#!/usr/bin/env python3
"""Mirror Instagram posts to the Facebook Page "The AyurPet" (588374454353569).

  python3 scripts/fb_mirror.py [--days 7] [--max 4] [--publish]

Reads recent posts on @ayurpetofficial and @ayurpet_global, skips any whose caption is already on the Page,
and re-posts the rest there: reels as Facebook Reels (falls back to a Page video), photos as photos, carousels
as one multi-photo post. Oldest first, at most --max per run. Without --publish it only prints the plan.

Rules it applies:
- Duplicate guard: the first 60 letters/digits of the Facebook text are compared with the Page's recent posts,
  videos and reels, so posts the team already shared to Facebook from the Instagram app are skipped.
- One copy per piece of content: a @ayurpet_global post is skipped when the calendar shows the same title was
  also posted on @ayurpetofficial (the Page is linked to the India account, so the India version goes up).
- A calendar entry with "facebook": false is never copied to the Page.
- Lines that ask people to follow an Instagram handle are dropped from the Facebook text.
Needs META_IG_TOKEN like ig.py (the cloud environment sets it to 'proxy'). Prints one JSON line per post and a
summary line. Never prints a token.
"""
import argparse, datetime as dt, glob, http.client, json, os, re, sys, time, urllib.request

sys.dont_write_bytecode = True  # no __pycache__ left behind in the cloud checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ig  # noqa: E402  (reuses its Graph API call, accounts and page ids)

PAGE = ig.PAGES["theayurpet"]
FOLLOW_LINE = re.compile(r"(?i)^\s*(if you.?re not following|follow @|follow us|follow for|follow karo)")


def get(path, params, tok=None, tries=5):
    """GET with retries: large Graph responses are sometimes cut off in transit (IncompleteRead)."""
    for i in range(tries):
        try:
            return ig.call("GET", path, params, tok=tok)
        except (http.client.IncompleteRead, ConnectionError, TimeoutError):
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def key(text):
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())[:60]


def fb_text(caption):
    lines = [ln for ln in (caption or "").splitlines() if not FOLLOW_LINE.match(ln)]
    return "\n".join(lines).strip()


def soft(fn, *a, **k):
    """Run an ig.call-based step; return (result, None) or (None, error text) instead of exiting."""
    try:
        return fn(*a, **k), None
    except SystemExit:
        return None, "see the ERROR line above"
    except Exception as e:  # network or JSON errors from the reel upload
        return None, f"{type(e).__name__}: {e}"


def page_texts(tok):
    seen = set()
    for edge, field in (("published_posts", "message"), ("videos", "description"), ("video_reels", "description")):
        r, err = soft(get, f"{PAGE}/{edge}", {"fields": field, "limit": 100}, tok=tok)
        for item in (r or {}).get("data", []):
            if item.get(field):
                seen.add(key(item[field]))
    return seen


def load_calendar(repo):
    entries = []
    for path in glob.glob(os.path.join(repo, "calendar", "*.json")):
        try:
            d = json.load(open(path, encoding="utf-8"))
        except Exception:
            continue
        entries += [e for e in (d if isinstance(d, list) else []) if isinstance(e, dict)]
    return entries


def captions_of(entry):
    c = entry.get("captions") or {}
    india = c.get("ayurpetofficial") or c.get("ayurpetofficial_india") or ""
    glob_ = c.get("ayurpet_global") or ""
    return india, glob_


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", "", (t or "").lower())[:40]


def kept_off_facebook(post, calendar):
    """True when the calendar entry for this post says "facebook": false (Karan wants it on Instagram only)."""
    k = key(post.get("caption"))
    return any(e.get("facebook") is False and k in {key(c) for c in captions_of(e) if c} for e in calendar)


def india_twin_posted(post, calendar, india_keys):
    """True when this @ayurpet_global post has an India twin in the calendar that is live on @ayurpetofficial."""
    k = key(post.get("caption"))
    for e in calendar:
        _, g = captions_of(e)
        if not g or key(g) != k:
            continue
        title = norm_title(e.get("title"))
        for twin in calendar:
            if "ayurpetofficial" not in (twin.get("accounts") or []):
                continue
            if twin is not e and norm_title(twin.get("title")) != title:
                continue
            india, _ = captions_of(twin)
            if india and key(india) in india_keys:
                return True
    return False


def post_reel(tok, url, text):
    start = ig.call("POST", f"{PAGE}/video_reels", {"upload_phase": "start"}, tok=tok)
    vid = start["video_id"]
    upload_url = start.get("upload_url") or f"https://rupload.facebook.com/video-upload/{ig.VER}/{vid}"
    # Meta's reel uploader refuses to fetch Instagram CDN links (403 destination filter), so send the bytes
    with urllib.request.urlopen(url, timeout=180) as r:
        body = r.read()
    req = urllib.request.Request(upload_url, data=body, method="POST",
                                 headers={"Authorization": f"OAuth {tok}", "offset": "0",
                                          "file_size": str(len(body)), "Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(req, timeout=300) as r:
        up = json.loads(r.read().decode() or "{}")
    if not up.get("success"):
        raise RuntimeError(f"reel upload not accepted: {up}")
    ig.call("POST", f"{PAGE}/video_reels", {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                                             "description": text}, tok=tok)
    return {"kind": "FB_REEL", "id": vid, "url": f"https://www.facebook.com/reel/{vid}"}


def post_video(tok, url, text):
    v = ig.call("POST", f"{PAGE}/videos", {"file_url": url, "description": text}, tok=tok)
    return {"kind": "FB_VIDEO", "id": v.get("id"), "url": f"https://www.facebook.com/{PAGE}/videos/{v.get('id')}"}


def post_photos(tok, urls, text):
    if len(urls) == 1:
        p = ig.call("POST", f"{PAGE}/photos", {"url": urls[0], "message": text}, tok=tok)
        return {"kind": "FB_PHOTO", "id": p.get("post_id") or p.get("id")}
    ids = [ig.call("POST", f"{PAGE}/photos", {"url": u, "published": "false"}, tok=tok)["id"] for u in urls[:10]]
    params = {"message": text}
    for i, fid in enumerate(ids):
        params[f"attached_media[{i}]"] = {"media_fbid": fid}
    p = ig.call("POST", f"{PAGE}/feed", params, tok=tok)
    return {"kind": "FB_ALBUM", "id": p.get("id")}


def mirror(tok, post, text):
    mt = post.get("media_type")
    if mt == "VIDEO":
        res, err = soft(post_reel, tok, post["media_url"], text)
        if res:
            return res
        print(f"note: Facebook Reel upload failed ({err}); posting as a Page video", file=sys.stderr)
        return post_video(tok, post["media_url"], text)
    if mt == "IMAGE":
        return post_photos(tok, [post["media_url"]], text)
    kids = (post.get("children") or {}).get("data", [])
    images = [c["media_url"] for c in kids if c.get("media_type") == "IMAGE" and c.get("media_url")]
    if images:
        return post_photos(tok, images, text)
    videos = [c["media_url"] for c in kids if c.get("media_type") == "VIDEO" and c.get("media_url")]
    if videos:
        return mirror(tok, {"media_type": "VIDEO", "media_url": videos[0]}, text)
    raise RuntimeError("no media URL to post")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=7, help="look back this many days (default 7)")
    ap.add_argument("--max", type=int, default=4, help="post at most this many per run (default 4)")
    ap.add_argument("--publish", action="store_true", help="actually post; without it, print the plan only")
    a = ap.parse_args()

    page = get(PAGE, {"fields": "access_token,name"})
    tok = page.get("access_token") or ig.die("no page token: the system user needs the Page with pages_manage_posts")
    on_fb = page_texts(tok)
    calendar = load_calendar(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.days)
    fields = "id,timestamp,caption,media_type,media_product_type,media_url,permalink,children{media_type,media_url}"

    posts = {}
    for acct in ("ayurpetofficial", "ayurpet_global"):
        posts[acct], after = [], None
        for _ in range(10):  # small pages: big media responses get cut off in transit
            r = get(f"{ig.ACCOUNTS[acct]}/media", {"fields": fields, "limit": 10, "after": after})
            batch = r.get("data", [])
            fresh = [p for p in batch if dt.datetime.strptime(p["timestamp"], "%Y-%m-%dT%H:%M:%S%z") >= since]
            posts[acct] += fresh
            after = (r.get("paging") or {}).get("cursors", {}).get("after")
            if len(fresh) < len(batch) or not after or not batch:
                break
    india_keys = {key(p.get("caption")) for p in posts["ayurpetofficial"]}

    todo, skipped = [], []
    for acct, items in posts.items():
        for p in items:
            row = {"account": acct, "ig": p.get("permalink"), "time": p["timestamp"], "type": p.get("media_type")}
            text = fb_text(p.get("caption"))
            if not key(text):
                skipped.append({**row, "result": "SKIPPED", "reason": "no caption to match on"})
            elif kept_off_facebook(p, calendar):
                skipped.append({**row, "result": "SKIPPED", "reason": "calendar says not on Facebook"})
            elif key(text) in on_fb:
                skipped.append({**row, "result": "SKIPPED", "reason": "already on Facebook"})
            elif acct == "ayurpet_global" and india_twin_posted(p, calendar, india_keys):
                skipped.append({**row, "result": "SKIPPED", "reason": "India version of the same post mirrors"})
            else:
                todo.append((p["timestamp"], row, p, text))
    todo.sort(key=lambda t: t[0])

    posted = failed = 0
    for _, row, p, text in todo[: a.max]:
        if not a.publish:
            ig.out({**row, "result": "WOULD_POST", "text_start": text[:60]}); continue
        res, err = soft(mirror, tok, p, text)
        if res:
            posted += 1; on_fb.add(key(text))
            ig.out({**row, "result": "POSTED", **res})
        else:
            failed += 1
            ig.out({**row, "result": "FAILED", "error": err})
    for s in skipped:
        ig.out(s)
    ig.out({"summary": True, "posted": posted, "failed": failed, "waiting": max(0, len(todo) - a.max),
            "to_post": len(todo), "already_or_skipped": len(skipped), "days": a.days,
            "mode": "publish" if a.publish else "dry-run"})


if __name__ == "__main__":
    main()
