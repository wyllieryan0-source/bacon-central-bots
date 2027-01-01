#!/usr/bin/env python3
"""Bacon Central automation: Nexus Mods updates + milestones, TAOM site watch, r/RealmOfThrones posts.

Commands (run one or 'all'):
  nexus      Nexus mod updates/new mods -> #mod-updates
  milestones Nexus download/endorsement milestones -> #mod-updates
  watch      taommod.com changelog/build/news/systems -> #site-watch
  reddit     r/RealmOfThrones new posts (needs Reddit API credentials; dormant) -> #reddit-posts
  all        everything above
"""
import base64
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
GAME = "mountandblade2bannerlord"
MOD_IDS = [15252, 15845]          # Procedural Scenes - Realm of Thrones; Grand Armada
AUTHOR = "llikebacon"
API = "https://api.nexusmods.com/v1"
DISCORD_API = "https://discord.com/api/v10"
GUILD_ID = "1588241274979225612"   # Bacon Central
WELCOME_CHANNEL_ID = "1588292571275468920"
WELCOME_RULES_CHANNEL_ID = "1588292619614822562"
WELCOME_GENERAL_CHANNEL_ID = "1588241275772215307"
SUBREDDIT = "RealmOfThrones"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
STATE_NEXUS = os.path.join(ROOT, "state_nexus.json")
STATE_MILESTONES = os.path.join(ROOT, "state_milestones.json")
STATE_SITEWATCH = os.path.join(ROOT, "state_sitewatch.json")
STATE_WELCOME = os.path.join(ROOT, "state_welcome.json")
STATE_REDDIT = os.path.join(ROOT, "state_reddit.json")
LOG_PATH = os.path.join(ROOT, "bot.log")

COLOR_NEXUS = 0xDA8E35
COLOR_GOLD = 0xFEE75C
COLOR_TAOM = 0x9B59B6
COLOR_TAOM_BUILD = 0x3498DB
COLOR_TAOM_NEWS = 0xE67E22
COLOR_TAOM_SYSTEMS = 0x1ABC9C
COLOR_REDDIT = 0xFF4500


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


def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def webhook_send(url, username, content=None, embeds=None):
    payload = {"username": username}
    if content:
        payload["content"] = content[:2000]
    if embeds:
        payload["embeds"] = embeds
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json", "User-Agent": "BaconCentralBot/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status


def webhook_post(url, content, username="Nexus Mods", avatar_url=None):
    payload = {"username": username, "content": content[:2000]}
    if avatar_url:
        payload["avatar_url"] = avatar_url
    return webhook_send(url, username, content=content)


def cut(text, n):
    text = (text or "").strip()
    if len(text) <= n:
        return text
    return text[: n - 1].rstrip() + "…"


def strip_tags(fragment):
    fragment = re.sub(r"<script.*?</script>|<style.*?</style>", " ", fragment or "", flags=re.S)
    fragment = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>", "\n", fragment or "", flags=re.I)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    fragment = html.unescape(fragment)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in fragment.splitlines()]
    return "\n".join(ln for ln in lines if ln)


# ---------------- Nexus ----------------
def mod_url(mid):
    return f"https://www.nexusmods.com/{GAME}/mods/{mid}"


def changelog_text(val):
    if not val:
        return ""
    if isinstance(val, list):
        return "\n".join(str(x) for x in val if x).strip()
    return str(val).strip()


def nexus_embed(name, ver, mid, changelog, summary, picture_url, footer_extra=""):
    body = changelog or summary or "No changelog text provided."
    embed = {
        "title": cut(f"{name} — v{ver}", 250),
        "url": mod_url(mid),
        "description": cut(body, 3900),
        "color": COLOR_NEXUS,
        "footer": {"text": cut(f"Nexus Mods · Mod {mid}{footer_extra}", 2000)},
    }
    if picture_url:
        embed["thumbnail"] = {"url": picture_url}
    return embed


def run_nexus():
    key = setting("NEXUS_API_KEY", "nexus_api_key.txt")
    hook = setting("DISCORD_MOD_UPDATES_WEBHOOK", "webhook_mod_updates.txt")
    state = load_state(STATE_NEXUS)
    state.setdefault("mods", {})
    state.setdefault("latest_seen", [])
    state.setdefault("announced", [])

    if not state.get("initialized"):
        for mid in MOD_IDS:
            try:
                m = api_get(f"games/{GAME}/mods/{mid}.json", key)
                try:
                    cl = api_get(f"games/{GAME}/mods/{mid}/changelogs.json", key)
                    keys = list(cl.keys())
                except Exception as e:
                    log(f"changelog seed failed {mid}: {e}")
                    keys = [str(m.get("version"))] if m.get("version") else []
                state["mods"][str(mid)] = {
                    "version": m.get("version"),
                    "updated_timestamp": m.get("updated_timestamp"),
                    "event_key": f"{m.get('version')}|{m.get('updated_timestamp')}",
                    "known_changelogs": keys,
                    "posted_versions": [str(m.get("version"))] if m.get("version") else [],
                }
                log(f"seeded mod {mid}: v{m.get('version')} ({m.get('updated_time')})")
            except Exception as e:
                log(f"seed mod {mid} failed: {e}")
        try:
            latest = api_get(f"games/{GAME}/mods/latest_added.json", key)
            state["latest_seen"] = [str(m.get("mod_id")) for m in latest if m.get("mod_id")]
            log(f"seeded latest_added ({len(state['latest_seen'])} ids)")
        except Exception as e:
            log(f"seed latest_added failed: {e}")
        state["initialized"] = True
        state["last_run"] = time.time()
        save_state(STATE_NEXUS, state)
        return

    changed = False
    for mid in MOD_IDS:
        smid = str(mid)
        try:
            m = api_get(f"games/{GAME}/mods/{mid}.json", key)
        except Exception as e:
            log(f"mod fetch failed {mid}: {e}")
            continue
        try:
            cl = api_get(f"games/{GAME}/mods/{mid}/changelogs.json", key)
        except Exception as e:
            log(f"changelog fetch failed {mid}: {e}")
            cl = None

        cur_ver = str(m.get("version") or "")
        cur_ts = m.get("updated_timestamp")
        event_key = f"{cur_ver}|{cur_ts}"
        prev = state["mods"].get(smid)
        if prev is None or "event_key" not in prev:
            keys = list(cl.keys()) if cl else ([cur_ver] if cur_ver else [])
            state["mods"][smid] = {
                "version": cur_ver, "updated_timestamp": cur_ts, "event_key": event_key,
                "known_changelogs": keys, "posted_versions": [cur_ver] if cur_ver else [],
            }
            changed = True
            continue

        name = m.get("name") or f"Mod {mid}"
        summary = (m.get("summary") or "").strip()
        picture = m.get("picture_url")
        known = list(prev.get("known_changelogs", []))
        posted = list(prev.get("posted_versions", []))
        new_keys = [k for k in (cl.keys() if cl else []) if k not in known]
        posted_now = set()
        ok_all = True

        # 1) the mod metadata changed (new version and/or new file timestamp)
        if event_key != prev.get("event_key"):
            ver = cur_ver or "new version"
            body = changelog_text((cl or {}).get(ver)) or summary
            embed = nexus_embed(name, ver, mid, body, summary, picture)
            try:
                webhook_send(hook, "Nexus Mods", embeds=[embed])
                log(f"posted update for {mid} v{ver}")
                posted_now.add(ver)
            except Exception as e:
                ok_all = False
                log(f"webhook post failed for {mid} v{ver}: {e}")

        # 2) changelog entries that appeared while mod.json still shows an older version
        for k in reversed(new_keys):
            if k == cur_ver and event_key != prev.get("event_key"):
                continue  # already covered by the metadata update above
            body = changelog_text((cl or {}).get(k))
            embed = nexus_embed(name, k, mid, body, summary, picture, " · new changelog entry")
            try:
                webhook_send(hook, "Nexus Mods", embeds=[embed])
                log(f"posted changelog entry for {mid} v{k}")
                posted_now.add(k)
            except Exception as e:
                ok_all = False
                log(f"webhook post failed for {mid} changelog v{k}: {e}")

        if ok_all:
            for k in posted_now:
                if k not in posted:
                    posted.append(k)
            state["mods"][smid] = {
                "version": cur_ver, "updated_timestamp": cur_ts, "event_key": event_key,
                "known_changelogs": list(cl.keys()) if cl else known,
                "posted_versions": posted[-20:],
            }
            if state["mods"][smid] != prev:
                changed = True

    # new mods by the author, caught while in the game's latest_added feed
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
                changed = True
                continue
            if AUTHOR not in (author, uploader):
                continue  # not ours; don't store, just look again next poll
            name = m.get("name") or f"Mod {mid}"
            summary = (m.get("summary") or "").strip()
            ver = m.get("version")
            embed = {
                "title": cut(f"New mod: {name}" + (f" (v{ver})" if ver else ""), 250),
                "url": mod_url(mid),
                "description": cut(summary or "A new mod by lLikeBacon.", 3900),
                "color": COLOR_NEXUS,
                "footer": {"text": f"Nexus Mods · Mod {mid} · by lLikeBacon"},
            }
            if m.get("picture_url"):
                embed["thumbnail"] = {"url": m.get("picture_url")}
            try:
                webhook_send(hook, "Nexus Mods", embeds=[embed])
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


# ---------------- Nexus milestones ----------------
def dl_step(n):
    if n < 2000:
        return 100
    if n < 10000:
        return 250
    return 500


def endorsement_step(n):
    return 10 if n < 100 else 25


def run_milestones():
    key = setting("NEXUS_API_KEY", "nexus_api_key.txt")
    hook = setting("DISCORD_MOD_UPDATES_WEBHOOK", "webhook_mod_updates.txt")
    state = load_state(STATE_MILESTONES)
    state.setdefault("mods", {})
    first = not state.get("initialized")
    changed = False

    for mid in MOD_IDS:
        smid = str(mid)
        try:
            m = api_get(f"games/{GAME}/mods/{mid}.json", key)
        except Exception as e:
            log(f"milestone fetch failed {mid}: {e}")
            continue
        name = m.get("name") or f"Mod {mid}"
        picture = m.get("picture_url")
        downloads = int(m.get("mod_downloads") or 0)
        endorsements = int(m.get("endorsement_count") or 0)
        cur_dl_mark = (downloads // dl_step(downloads)) * dl_step(downloads) if downloads else 0
        cur_en_mark = (endorsements // endorsement_step(endorsements)) * endorsement_step(endorsements) if endorsements else 0
        prev = state["mods"].get(smid)
        if prev is None or first:
            state["mods"][smid] = {
                "downloads": downloads, "endorsements": endorsements,
                "dl_milestone": cur_dl_mark, "endorsement_milestone": cur_en_mark,
            }
            changed = True
            log(f"milestone seed {mid}: {downloads} downloads, {endorsements} endorsements")
            continue

        new = dict(prev)
        new["downloads"] = downloads
        new["endorsements"] = endorsements
        milestone_changed = False

        if cur_dl_mark > int(prev.get("dl_milestone", 0)):
            embed = {
                "title": cut(f"{name} reached {cur_dl_mark:,} downloads!", 250),
                "url": mod_url(mid),
                "description": f"**{name}** just passed **{cur_dl_mark:,}** downloads on Nexus Mods.",
                "color": COLOR_GOLD,
                "footer": {"text": f"Nexus Mods · Mod {mid} milestone"},
            }
            if picture:
                embed["thumbnail"] = {"url": picture}
            try:
                webhook_send(hook, "Nexus Mods", embeds=[embed])
                log(f"milestone post {mid}: {cur_dl_mark} downloads")
                new["dl_milestone"] = cur_dl_mark
                milestone_changed = True
            except Exception as e:
                log(f"milestone webhook failed {mid} downloads: {e}")

        if cur_en_mark > int(prev.get("endorsement_milestone", 0)):
            embed = {
                "title": cut(f"{name} reached {cur_en_mark} endorsements!", 250),
                "url": mod_url(mid),
                "description": f"**{name}** now has **{cur_en_mark}** endorsements on Nexus Mods.",
                "color": COLOR_GOLD,
                "footer": {"text": f"Nexus Mods · Mod {mid} milestone"},
            }
            if picture:
                embed["thumbnail"] = {"url": picture}
            try:
                webhook_send(hook, "Nexus Mods", embeds=[embed])
                log(f"milestone post {mid}: {cur_en_mark} endorsements")
                new["endorsement_milestone"] = cur_en_mark
                milestone_changed = True
            except Exception as e:
                log(f"milestone webhook failed {mid} endorsements: {e}")

        if milestone_changed:
            state["mods"][smid] = new
            changed = True

    if changed or first:
        state["initialized"] = True
        state["last_run"] = time.time()
        save_state(STATE_MILESTONES, state)


# ---------------- TAOM site watch (taommod.com) ----------------
TAOM = "https://taommod.com"
YOUTUBE_CHANNEL_ID = "UCzSyqRzbzZnMA9WrhqJ54Kg"  # @haterade_industries (TAOM lead)


def parse_taom_changelog(page):
    """Return the newest release on /changelog/: dict(version, date, title, bullets)."""
    for attrs, inner in re.findall(r"<article([^>]*release-card[^>]*)>(.*?)</article>", page, re.S):
        vm = re.search(r'id="v([^"]+)"', attrs)
        bm = re.search(r'class="release-version[^"]*"[^>]*>(.*?)</span>', inner, re.S)
        version = strip_tags(vm.group(1) if vm else (bm.group(1) if bm else ""))
        dm = re.search(r'class="release-date[^"]*"[^>]*>(.*?)</p>', inner, re.S)
        tm = re.search(r"<h2[^>]*>(.*?)</h2>", inner, re.S)
        bdm = re.search(r'class="release-body[^"]*"[^>]*>(.*?)</div>', inner, re.S)
        bullets = [strip_tags(li) for li in re.findall(r"<li[^>]*>(.*?)</li>", bdm.group(1) if bdm else inner, re.S)]
        bullets = [re.sub(r"\s+", " ", b).strip() for b in bullets if b.strip()]
        if version:
            return {
                "version": version,
                "date": strip_tags(dm.group(1)) if dm else "",
                "title": strip_tags(tm.group(1)) if tm else "",
                "bullets": bullets,
            }
    return None


def parse_taom_news(page):
    """Return news-entry cards on /news/ in page order (newest first): list of dict(href,title,summary,meta)."""
    out = []
    for inner in re.findall(r'<article[^>]*class="[^"]*news-entry[^"]*"[^>]*>(.*?)</article>', page, re.S):
        hm = re.search(r'<h3[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', inner, re.S)
        if not hm:
            continue
        sm = re.search(r"<p[^>]*>(.*?)</p>", inner, re.S)
        mm = re.search(r'class="post-meta-line[^"]*"[^>]*>(.*?)</div>', inner, re.S)
        out.append({
            "href": hm.group(1).strip(),
            "title": re.sub(r"\s+", " ", strip_tags(hm.group(2))).strip(),
            "summary": re.sub(r"\s+", " ", strip_tags(sm.group(1) if sm else "")).strip(),
            "meta": re.sub(r"\s+", " ", strip_tags(mm.group(1) if mm else "")).strip(),
        })
    return out


def parse_taom_systems_rss(xml_text):
    out = []
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return out
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = re.sub(r"\s+", " ", strip_tags(item.findtext("description") or "")).strip()
        if link:
            out.append({"title": title, "link": link, "summary": desc})
    return out


def run_sitewatch():
    try:
        hook = setting("DISCORD_SITE_WATCH_WEBHOOK", "webhook_site_watch.txt")
    except Exception as e:
        log(f"sitewatch skipped: {e}")
        return
    state = load_state(STATE_SITEWATCH)
    first = not state.get("initialized")
    changed = False
    username = "Site Watch"

    # 1) website changelog (/changelog/)
    try:
        rel = parse_taom_changelog(http_get(f"{TAOM}/changelog/"))
        if rel:
            if first or state.get("changelog_version") != rel["version"]:
                if not first:
                    desc = f"**{rel['date']} — {rel['title']}**"
                    if rel["bullets"]:
                        desc += "\n" + "\n".join("• " + b for b in rel["bullets"])
                    embed = {
                        "title": cut(f"TAOM website updated — v{rel['version']}", 250),
                        "url": f"{TAOM}/changelog/",
                        "description": cut(desc, 3900),
                        "color": COLOR_TAOM,
                        "footer": {"text": "taommod.com · website changelog"},
                    }
                    try:
                        webhook_send(hook, username, embeds=[embed])
                        log(f"sitewatch posted changelog v{rel['version']}")
                        state["changelog_version"] = rel["version"]
                        changed = True
                    except Exception as e:
                        log(f"sitewatch changelog post failed: {e}")
                else:
                    state["changelog_version"] = rel["version"]
                    changed = True
                    log(f"sitewatch seeded changelog v{rel['version']}")
    except Exception as e:
        log(f"sitewatch changelog fetch failed: {e}")

    # 2) download page public build (/download/)
    try:
        page = http_get(f"{TAOM}/download/")
        text = re.sub(r"\s+", " ", strip_tags(page))
        bm = re.search(r"current Public Build is v([0-9][0-9A-Za-z.\-]*)", text)
        if bm:
            build = bm.group(1).rstrip(".")
            if first or state.get("public_build") != build:
                if not first:
                    desc = f"TAOM's current Public Build is **v{build}**."
                    if "no longer on Nexus Mods" in text:
                        desc += "\nThe download page notes TAOM is no longer on Nexus Mods; it comes from the TAOM Launcher."
                    embed = {
                        "title": cut(f"TAOM Public Build updated — v{build}", 250),
                        "url": f"{TAOM}/download/",
                        "description": desc,
                        "color": COLOR_TAOM_BUILD,
                        "footer": {"text": "taommod.com · download"},
                    }
                    try:
                        webhook_send(hook, username, embeds=[embed])
                        log(f"sitewatch posted public build v{build}")
                        state["public_build"] = build
                        changed = True
                    except Exception as e:
                        log(f"sitewatch build post failed: {e}")
                else:
                    state["public_build"] = build
                    changed = True
                    log(f"sitewatch seeded public build v{build}")
    except Exception as e:
        log(f"sitewatch download fetch failed: {e}")

    # 3) news posts (/news/)
    try:
        news = parse_taom_news(http_get(f"{TAOM}/news/"))
        seen = list(state.get("news", []))
        if first:
            state["news"] = [n["href"] for n in news][:50]
            changed = True
            log(f"sitewatch seeded news ({len(news)})")
        else:
            new_items = [n for n in news if n["href"] not in seen]
            for n in reversed(new_items):  # oldest first
                embed = {
                    "title": cut(f"TAOM news: {n['title']}", 250),
                    "url": f"{TAOM}{n['href']}" if n["href"].startswith("/") else n["href"],
                    "description": cut(n["summary"] or "New post on taommod.com.", 3900),
                    "color": COLOR_TAOM_NEWS,
                    "footer": {"text": cut("taommod.com · news" + (f" · {n['meta']}" if n["meta"] else ""), 2000)},
                }
                try:
                    webhook_send(hook, username, embeds=[embed])
                    log(f"sitewatch posted news {n['href']}")
                    seen.insert(0, n["href"])
                    changed = True
                except Exception as e:
                    log(f"sitewatch news post failed: {e}")
            state["news"] = seen[:50]
    except Exception as e:
        log(f"sitewatch news fetch failed: {e}")

    # 4) systems essays RSS (/systems/rss.xml)
    try:
        items = parse_taom_systems_rss(http_get(f"{TAOM}/systems/rss.xml"))
        seen = list(state.get("systems", []))
        if first:
            state["systems"] = [i["link"] for i in items][:50]
            changed = True
            log(f"sitewatch seeded systems ({len(items)})")
        else:
            new_items = [i for i in items if i["link"] not in seen]
            for i in reversed(new_items):  # oldest first
                embed = {
                    "title": cut(f"TAOM Systems: {i['title']}", 250),
                    "url": i["link"],
                    "description": cut(i["summary"] or "New essay on TAOM Systems.", 3900),
                    "color": COLOR_TAOM_SYSTEMS,
                    "footer": {"text": "taommod.com · systems essay"},
                }
                try:
                    webhook_send(hook, username, embeds=[embed])
                    log(f"sitewatch posted systems {i['link']}")
                    seen.insert(0, i["link"])
                    changed = True
                except Exception as e:
                    log(f"sitewatch systems post failed: {e}")
            state["systems"] = seen[:50]
    except Exception as e:
        log(f"sitewatch systems fetch failed: {e}")

    # 5) YouTube uploads from @haterade_industries (TAOM lead)
    try:
        feed = http_get(f"https://www.youtube.com/feeds/videos.xml?channel_id={YOUTUBE_CHANNEL_ID}")
        vids = []
        for entry in re.findall(r"<entry>(.*?)</entry>", feed, re.S):
            vm = re.search(r"<yt:videoId>([^<]+)</yt:videoId>", entry)
            tm = re.search(r"<title>(.*?)</title>", entry, re.S)
            lm = re.search(r'<link rel="alternate" href="([^"]+)"', entry)
            if not vm:
                continue
            vids.append({
                "id": vm.group(1).strip(),
                "title": html.unescape(tm.group(1).strip()) if tm else "New video",
                "url": html.unescape(lm.group(1).strip()) if lm else f"https://www.youtube.com/watch?v={vm.group(1).strip()}",
            })
        seen = list(state.get("youtube", []))
        if first or "youtube" not in state:
            state["youtube"] = [v["id"] for v in vids][:50]
            changed = True
            log(f"sitewatch seeded youtube ({len(vids)})")
        else:
            new_items = [v for v in vids if v["id"] not in seen]
            for v in reversed(new_items):  # oldest first
                embed = {
                    "title": cut(f"TAOM YouTube: {v['title']}", 250),
                    "url": v["url"],
                    "description": "New video from Haterade (@haterade_industries), TAOM's lead.",
                    "color": 0xFF0000,
                    "footer": {"text": "YouTube · @haterade_industries"},
                }
                try:
                    webhook_send(hook, username, embeds=[embed])
                    log(f"sitewatch posted youtube {v['id']} {v['title'][:60]}")
                    seen.insert(0, v["id"])
                    changed = True
                except Exception as e:
                    log(f"sitewatch youtube post failed: {e}")
            state["youtube"] = seen[:50]
    except Exception as e:
        log(f"sitewatch youtube fetch failed: {e}")

    if first:
        state["initialized"] = True
        changed = True
    if changed:
        state["last_run"] = time.time()
        save_state(STATE_SITEWATCH, state)


# ---------------- Welcome bot (Bacon Central) ----------------
def discord_api(token, method, path, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        f"{DISCORD_API}/{path}", data=data, method=method,
        headers={"Authorization": "Bot " + token, "User-Agent": "DiscordBot (https://baconcentral.local, 1.0)",
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode("utf-8", "ignore")
        return r.status, (json.loads(body) if body else {})


def run_welcome():
    try:
        token = setting("DISCORD_BOT_TOKEN", "discord_bot_token.txt")
    except Exception as e:
        log(f"welcome skipped: {e}")
        return
    state = load_state(STATE_WELCOME)
    state.setdefault("members", {})
    try:
        members = []
        after = None
        while True:
            q = f"guilds/{GUILD_ID}/members?limit=1000"
            if after:
                q += f"&after={after}"
            _, batch = discord_api(token, "GET", q)
            if not isinstance(batch, list):
                log(f"welcome member fetch unexpected response: {str(batch)[:200]}")
                return
            members.extend(batch)
            if len(batch) < 1000:
                break
            after = (batch[-1].get("user") or {}).get("id")
        current = {}
        for m in members:
            u = m.get("user") or {}
            uid = u.get("id")
            if not uid:
                continue
            current[uid] = {"joined_at": m.get("joined_at") or "", "bot": bool(u.get("bot")), "name": u.get("username") or ""}
    except Exception as e:
        log(f"welcome member fetch failed: {e}")
        return

    first = not state.get("initialized")
    changed = False
    if first:
        state["members"] = {uid: {"joined_at": v["joined_at"]} for uid, v in current.items()}
        state["initialized"] = True
        changed = True
        log(f"welcome seeded ({len(current)} members)")
    else:
        prev = set(state.get("members", {}).keys())
        new_ids = [uid for uid in current if uid not in prev]
        new_ids.sort(key=lambda uid: current[uid]["joined_at"])
        posted = set()
        for uid in new_ids:
            info = current[uid]
            if info["bot"]:
                continue
            content = (f"👋 Welcome to **Bacon Central**, <@{uid}>!\n"
                       f"Check out <#{WELCOME_RULES_CHANNEL_ID}> and say hi in <#{WELCOME_GENERAL_CHANNEL_ID}> — "
                       f"mod updates, support and showcase for my mods are under **My Mods**. Enjoy your stay!")
            try:
                discord_api(token, "POST", f"channels/{WELCOME_CHANNEL_ID}/messages",
                            {"content": content, "allowed_mentions": {"parse": [], "users": [uid]}})
                log(f"welcome posted for {info['name']} ({uid})")
                posted.add(uid)
                changed = True
            except Exception as e:
                log(f"welcome post failed for {uid}: {e}")
        keep = {}
        for uid, v in current.items():
            if uid in prev or uid in posted or v["bot"]:
                keep[uid] = {"joined_at": v["joined_at"]}
        if keep != state.get("members", {}):
            state["members"] = keep
            changed = True
    if changed:
        state["last_run"] = time.time()
        save_state(STATE_WELCOME, state)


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
        content = f"**New post in r/{SUBREDDIT}**\n[{p['title'].replace('*', '').replace('_', '')}]({p['url']})"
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
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd == "nexus":
        run_nexus()
    elif cmd == "milestones":
        run_milestones()
    elif cmd == "watch":
        run_sitewatch()
    elif cmd == "welcome":
        run_welcome()
    elif cmd == "all":
        run_nexus()
        run_milestones()
        run_sitewatch()
        run_welcome()
    elif cmd == "test-embeds":
        hook = setting("DISCORD_MOD_UPDATES_WEBHOOK", "webhook_mod_updates.txt")
        webhook_send(hook, "Nexus Mods", embeds=[{
            "title": "Bacon Central test embed", "url": "https://www.nexusmods.com/mountandblade2bannerlord/mods/15252",
            "description": "Test embed — safe to delete.", "color": COLOR_NEXUS,
            "footer": {"text": "Nexus Mods · test"},
        }])
        log("test embed sent")
    else:
        print("usage: bot.py [all|nexus|milestones|watch|reddit|test-embeds]")
