# Bacon Central bots (GitHub Actions)

Repository: https://github.com/wyllieryan0-source/bacon-central-bots

Every 10 minutes GitHub runs `python bot.py all` on a public-repo runner (no PC needed):

| Bot | What it watches | Where it posts |
| --- | --- | --- |
| **Nexus Mods** | Mods `15252` (Procedural Scenes - Realm of Thrones) and `15845` (Grand Armada): version/update changes, plus new changelog versions that appear before Nexus updates the mod version field; also new mods by `lLikeBacon` in `latest_added.json` | `#mod-updates` webhook, embeds with changelog + thumbnail |
| **Nexus Mods (milestones)** | Download and endorsement milestones for the two mods (downloads every 1/2.5/5 hundred depending on size, endorsements every 10/25) | `#mod-updates` webhook, gold embed |
| **Site Watch** | `taommod.com`: website changelog top release (`/changelog/`), current Public Build (`/download/`), new news posts (`/news/`) and new Systems essays (`/systems/rss.xml`); plus new YouTube uploads from `@haterade_industries` (TAOM lead) | `#site-watch` webhook (RoT Evidence, private) |
| **r/RealmOfThrones** | New subreddit posts — **dormant**, see below | `#reddit-posts` webhook |

Secrets set in the repo (Settings -> Secrets and variables -> Actions):
- `NEXUS_API_KEY`
- `DISCORD_MOD_UPDATES_WEBHOOK`
- `DISCORD_REDDIT_POSTS_WEBHOOK`
- `DISCORD_SITE_WATCH_WEBHOOK`
- `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` — not set

State files (`state_nexus.json`, `state_milestones.json`, `state_sitewatch.json`, `state_reddit.json`) are committed back by the workflow only when something changed. `heartbeat.txt` is refreshed every 14 days so GitHub doesn't disable the schedule after 60 days of quiet.

## Reddit (local only while PC is on)
Reddit retired RSS in Nov 2026, blocks anonymous/datacenter access, and new API app creation returns "Max clients have been reached" (checked 31 Dec 2026). So the cloud Reddit job stays skipped. The local OpenCode automation "Bacon Central - r/RealmOfThrones new posts" runs every 5 minutes using the real Chrome session and posts new links to `#reddit-posts`. If Reddit API credentials ever exist, add `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` and the cloud job will start working with no code changes.

## Server notes
- `#site-watch` lives under RoT Evidence (private: Moderator + Evidence Access + owner).
- Webhook identities: `Nexus Mods` -> `#mod-updates`, `Site Watch` -> `#site-watch`, `r/RealmOfThrones` -> `#reddit-posts`.
