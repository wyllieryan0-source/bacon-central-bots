# Bacon Central bots (GitHub Actions)

Repository: https://github.com/wyllieryan0-source/bacon-central-bots

Run by **Google Apps Script** project "Bacon Central Cloud Scheduler" (wyllieryan0@gmail.com, time trigger **every 5 minutes**) which calls the GitHub API `workflow_dispatch` for `bots.yml` (ref `main`). GitHub's own cron was too unreliable on this repo and is only a fallback.

`python bot.py all` runs:
| Bot | What it watches | Where it posts |
| --- | --- | --- |
| **Nexus Mods** | Mods `15252` (Procedural Scenes - Realm of Thrones) and `15845` (Grand Armada): version/timestamp updates + new `changelogs.json` keys; new mods by `lLikeBacon` in `latest_added.json` | `#mod-updates` as "Nexus Mods" (embeds) |
| **Nexus milestones** | Downloads (step 100/250/500) and endorsements (10/25) for both mods | `#mod-updates` (gold embeds) |
| **Site Watch** | `taommod.com`: `/changelog/` top release, `/download/` Public Build, `/news/` cards, `/systems/rss.xml`, and YouTube uploads for `@haterade_industries` | `#site-watch` as "Site Watch" (RoT Evidence, private) |
| **Welcome bot** | Discord guild members list (`GET /guilds/{guild}/members`, Server Members Intent); new human members since last run | `#welcome` as bot user "Bacon Central Welcome" (`POST /channels/{welcome}/messages`), state `state_welcome.json` |

Reddit is intentionally **not** tracked anymore.

Secrets in the repo: `NEXUS_API_KEY`, `DISCORD_MOD_UPDATES_WEBHOOK`, `DISCORD_SITE_WATCH_WEBHOOK`, `DISCORD_BOT_TOKEN` (Bacon Central Welcome bot token, app id 1588401800388677747).
State files (`state_nexus.json`, `state_milestones.json`, `state_sitewatch.json`) are committed by the workflow only when something changed. `heartbeat.txt` is refreshed when older than 14 days.
`bot.py` still contains a dormant Reddit OAuth function, but it is not called by `all`.

Server notes:
- `#site-watch` is private (Moderator + Evidence Access + owner).
- Roles: tuff ppl (honorary, 0 perms, highest), Moderator (red, 7 perms), Contributor (green), Evidence Access (blue), Mod Creator (gold), Submodder (purple), Beta Tester (teal), Supporter (pink), Helper (orange).
