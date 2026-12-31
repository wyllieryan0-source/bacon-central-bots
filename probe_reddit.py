"""Diagnostic: test which public Reddit sources work from a GitHub runner."""
import urllib.request
import urllib.error
import ssl

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
URLS = [
    "https://api.reddit.com/r/RealmOfThrones/new?limit=5",
    "https://old.reddit.com/r/RealmOfThrones/new.json?limit=5",
    "https://old.reddit.com/r/RealmOfThrones/new/.rss",
    "https://www.reddit.com/r/RealmOfThrones/new.rss",
    "https://www.reddit.com/r/RealmOfThrones/new/.rss?limit=25",
    "https://www.reddit.com/svc/shreddit/community-more-posts/new/?name=RealmOfThrones",
    "https://api.pullpush.io/reddit/search/submission/?subreddit=RealmOfThrones&size=10&sort=desc&sort_type=created_utc",
    "https://arctic-shift.photon-reddit.com/api/posts/search?subreddit=RealmOfThrones&limit=10&sort=desc",
    "https://arctic-shift.photon-reddit.com/api/posts/search?subreddit=RealmOfThrones&limit=10",
    "https://redlib.catsarch.com/r/RealmOfThrones/new",
    "https://safereddit.com/r/RealmOfThrones/new",
    "https://redlib.perennialte.ch/r/RealmOfThrones/new",
    "https://rl.bloat.cat/r/RealmOfThrones/new",
    "https://redlib.privacyredirect.com/r/RealmOfThrones/new",
    "https://l.opnxng.com/r/RealmOfThrones/new",
    "https://redlib.freedit.eu/r/RealmOfThrones/new",
    "https://libreddit.privacydev.net/r/RealmOfThrones/new",
    "https://redlib.kittywi.re/r/RealmOfThrones/new",
    "https://rsshub.app/reddit/r/RealmOfThrones/new",
    "https://rsshub.rssforever.com/reddit/r/RealmOfThrones/new",
    "https://rsshub.pseudoyu.com/reddit/r/RealmOfThrones/new",
    "https://r.jina.ai/https://www.reddit.com/r/RealmOfThrones/new/",
    "https://api.allorigins.win/raw?url=https%3A%2F%2Fwww.reddit.com%2Fr%2FRealmOfThrones%2Fnew%2F.json",
]

for u in URLS:
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read(400)
            ct = r.headers.get("content-type", "")
            txt = raw.decode("utf-8", "ignore").replace("\n", " ")[:160]
            print(f"OK {r.status} {ct[:30]} | {u} | {txt}", flush=True)
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code} | {u}", flush=True)
    except Exception as e:
        print(f"ERR {type(e).__name__}:{str(e)[:60]} | {u}", flush=True)
