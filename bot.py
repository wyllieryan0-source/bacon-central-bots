#!/usr/bin/env python3
"""Bacon Central automation: Nexus Mods updates -> #mod-updates, r/RealmOfThrones posts -> #reddit-posts."""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
GAME = "mountandblade2bannerlord"
MOD_IDS = [15252, 15845]          # Procedural Scenes - Realm of Thrones; Grand Armada
AUTHOR = "llikebacon"
API = "https://api.nexusmods.com/v1"
SUBREDDIT = "RealmOfThrones"
STATE_NEXUS = os.path.join(ROOT, "state_nexus.json")
STATE_REDDIT = os.path.join(ROOT, "state_reddit.json")
LOG_PATH = os.path.join(ROOT, "bot.log")


def log(msg):
    line = f"[{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}Z] {msg}"
    print(line)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def setting(env_name, filename):
    v = os.environ.get(env_name)
    if v:
        return v.strip()
    path = os.path.join(ROOT, filename)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    raise RuntimeError(f"missing setting {env_name} / {filename}")


def load_state(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(path, state):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def api_get(path, key):
    url = f"{API}/{path}"
    req = urllib.request.Request(url, headers={"apikey": key, "User-Agent": "BaconCentralBot/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def webhook_post(url, content, username="Nexus Mods", avatar_url=None):
    payload = {"username": username, "content": content[:2000]}
    if avatar_url:
        payload["avatar_url"] = avatar_url
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json", "User-Agent": "BaconCentralBot/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status


# ---------------- Nexus ----------------
def mod_url(mid):
    return f"https://www.nexusmods.com/{GAME}/mods/{mid}"


def fetch_changelog(mid, version, key):
    try:
        cl = api_get(f"games/{GAME}/mods/{mid}/changelogs.json", key)
        val = cl.get(str(version))
        if not val:
            return ""
        if isinstance(val, list):
            text = "\n".join(str(x) for x in val if x)
        else:
            text = str(val)
        return text.strip()
    except Exception as e:
        log(f"changelog fetch failed for {mid} v{version}: {e}")
        return ""


def run_nexus():
    key = setting("NEXUS_API_KEY", "nexus_api_key.txt")
    hook = setting("DISCORD_MOD_UPDATES_WEBHOOK", "webhook_mod_updates.txt")
    state = load_state(STATE_NEXUS)
    state.setdefault("mods", {})
    state.setdefault("latest_seen", [])

    if not state.get("initialized"):
        for mid in MOD_IDS:
            try:
                m = api_get(f"games/{GAME}/mods/{mid}.json", key)
                state["mods"][str(mid)] = {"version": m.get("version"), "updated_timestamp": m.get("updated_timestamp")}
                log(f"seeded mod {mid}: v{m.get('version')} ({m.get('updated_time')})")
            except Exception as e:
                log(f"seed mod {mid} failed: {e}")
        try:
            latest = api_get(f"games/{GAME}/mods/latest_added.json", key)
            ids = [str(m.get("mod_id")) for m in latest if m.get("mod_id")]
            state["latest_seen"] = ids
            log(f"seeded latest_added ({len(ids)} ids)")
        except Exception as e:
            log(f"seed latest_added failed: {e}")
        state["initialized"] = True
        state["last_run"] = time.time()
        save_state(STATE_NEXUS, state)
        return

    changed = False
    for mid in MOD_IDS:
        try:
            m = api_get(f"games/{GAME}/mods/{mid}.json", key)
        except Exception as e:
            log(f"mod fetch failed {mid}: {e}")
            continue
        cur = {"version": m.get("version"), "updated_timestamp": m.get("updated_timestamp")}
        prev = state["mods"].get(str(mid))
        if prev is None:
            state["mods"][str(mid)] = cur
            changed = True
            continue
        if cur != prev:
            ver = str(m.get("version") or "new version")
            name = m.get("name") or f"Mod {mid}"
            log(f"change detected: {mid} {prev} -> {cur}")
            changelog = fetch_changelog(mid, ver, key) or (m.get("summary") or "").strip()
            content = f"**{name}** was updated to **v{ver}**\n{mod_url(mid)}\n\n{changelog}".strip()
            try:
                webhook_post(hook, content, "Nexus Mods", m.get("picture_url"))
                log(f"posted update for {mid} v{ver}")
                state["mods"][str(mid)] = cur
                changed = True
            except Exception as e:
                log(f"webhook post failed for {mid}: {e}")

    try:
        latest = api_get(f"games/{GAME}/mods/latest_added.json", key)
        seen = set(state.get("latest_seen", []))
        announced = set(state.get("announced", []))
        tracked = {str(x) for x in MOD_IDS}
        for m in reversed(latest):  # oldest -> newest
            mid = str(m.get("mod_id"))
            if not mid or mid in seen:
                continue
            author = (m.get("author") or "").lower()
            uploader = (m.get("uploaded_by") or "").lower()
            if mid in tracked or mid in announced:
                seen.add(mid)
                continue
            if AUTHOR not in (author, uploader):
                continue  # not ours; don't store, just look again next poll
            name = m.get("name") or f"Mod {mid}"
            summary = (m.get("summary") or "").strip()
            ver = m.get("version")
            content = f"**New mod posted: {name}**" + (f" (v{ver})" if ver else "") + f"\n{mod_url(mid)}"
            if summary:
                content += f"\n\n{summary}"
            try:
                webhook_post(hook, content, "Nexus Mods", m.get("picture_url"))
                log(f"posted new mod {mid} {name}")
                seen.add(mid)
                announced.add(mid)
                changed = True
            except Exception as e:
                log(f"webhook post failed for new mod {mid}: {e}")
        if changed:
            state["latest_seen"] = sorted(seen)[-100:]
            state["announced"] = sorted(announced)[-200:]
    except Exception as e:
        log(f"latest_added fetch failed: {e}")

    if changed:
        state["last_run"] = time.time()
        save_state(STATE_NEXUS, state)


# ---------------- Reddit ----------------
def reddit_token(client_id, client_secret):
    auth = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    data = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode()
    req = urllib.request.Request(
        "https://www.reddit.com/api/v1/access_token", data=data,
        headers={
            "Authorization": "Basic " + auth,
            "User-Agent": "script:BaconCentralBot:1.0 (by /u/CantThjnkOfAUsername)",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    tok = d.get("access_token")
    if not tok:
        raise RuntimeError(f"reddit token failed: {d}")
    return tok


def run_reddit():
    try:
        client_id = setting("REDDIT_CLIENT_ID", "reddit_client_id.txt")
        client_secret = setting("REDDIT_CLIENT_SECRET", "reddit_client_secret.txt")
    except Exception as e:
        log(f"reddit skipped: {e}")
        return
    hook = setting("DISCORD_REDDIT_POSTS_WEBHOOK", "webhook_reddit_posts.txt")
    state = load_state(STATE_REDDIT)
    state.setdefault("seen", [])
    try:
        tok = reddit_token(client_id, client_secret)
        url = f"https://oauth.reddit.com/r/{SUBREDDIT}/new?limit=25&raw_json=1"
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok, "User-Agent": "script:BaconCentralBot:1.0 (by /u/CantThjnkOfAUsername)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
        children = data.get("data", {}).get("children", [])
        posts = []
        for c in children:
            p = c.get("data") or {}
            pid = p.get("id")
            if not pid:
                continue
            posts.append({
                "id": pid,
                "title": (p.get("title") or "").strip()[:200],
                "url": "https://www.reddit.com" + (p.get("permalink") or ""),
                "author": p.get("author"),
                "created": p.get("created_utc"),
            })
    except Exception as e:
        log(f"reddit fetch failed: {e}")
        return
    seen = set(state.get("seen", []))
    if not state.get("initialized"):
        state["seen"] = [p["id"] for p in posts]
        state["initialized"] = True
        state["last_run"] = time.time()
        save_state(STATE_REDDIT, state)
        log(f"reddit seeded ({len(posts)} posts)")
        return
    fresh = [p for p in posts if p["id"] not in seen]
    changed = False
    for p in reversed(fresh):  # oldest -> newest
        safe = p["title"].replace("*", "").replace("_", "").replace("`", "")[:200]
        content = f"**New post in r/{SUBREDDIT}**\n[{safe}]({p['url']})"
        try:
            webhook_post(hook, content, f"r/{SUBREDDIT}")
            log(f"posted reddit post {p['id']} {p['title'][:80]}")
            seen.add(p["id"])
            changed = True
        except Exception as e:
            log(f"reddit webhook failed for {p['id']}: {e}")
    if changed:
        state["seen"] = list(seen)[-500:]
        state["last_run"] = time.time()
        save_state(STATE_REDDIT, state)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "nexus"
    if cmd == "nexus":
        run_nexus()
    elif cmd == "reddit":
        run_reddit()
    elif cmd == "all":
        run_nexus()
        run_reddit()
    elif cmd == "test-webhook":
        log(str(webhook_post(setting("DISCORD_MOD_UPDATES_WEBHOOK", "webhook_mod_updates.txt"), "Bacon Central Nexus bot test.", "Nexus Mods")))
    else:
        print("usage: bot.py [nexus|reddit|all|test-webhook]")
