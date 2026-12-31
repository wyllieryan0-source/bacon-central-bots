import urllib.request, urllib.error
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
for u in ["https://taommod.com/changelog/", "https://taommod.com/download/", "https://taommod.com/news/", "https://taommod.com/systems/rss.xml", "https://realmofthrones.wikioasis.org/wiki/ChangeLog", "https://www.moddb.com/mods/realm-of-thrones"]:
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml"})
        with urllib.request.urlopen(req, timeout=20) as r:
            b = r.read(1500)
            print("OK", r.status, r.headers.get("content-type", "")[:25], u, b[:80])
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, u)
    except Exception as e:
        print("ERR", type(e).__name__, str(e)[:60], u)
