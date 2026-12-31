# Bacon Central bots (GitHub Actions)

Repository: https://github.com/wyllieryan0-source/bacon-central-bots

Every 10 minutes GitHub runs `bot.py all`:
- **Nexus**: tracked mods `15252` (Procedural Scenes - Realm of Thrones) and `15845` (Grand Armada) — on a version/update change it fetches that version's changelog and posts it to the `#mod-updates` webhook in **Bacon Central** as "Nexus Mods". Also announces new mods by author `lLikeBacon` when they appear in `latest_added.json`.
- **Reddit**: `r/RealmOfThrones` new posts -> `#reddit-posts` webhook (as `r/RealmOfThrones`). **Dormant**: Reddit retired RSS feeds in Nov 2026, blocks anonymous JSON/plain HTTP from datacenter IPs, and new API app creation returns "Max clients have been reached" (checked Dec 31 2026 on both new and old Reddit). The workflow skips Reddit when `REDDIT_CLIENT_ID` is missing. If Reddit API credentials ever exist, add `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` to the repo secrets and the bot will pick it up (`oauth.reddit.com/r/RealmOfThrones/new`).

Secrets set in the repo (Settings -> Secrets and variables -> Actions):
- `NEXUS_API_KEY`
- `DISCORD_MOD_UPDATES_WEBHOOK`
- `DISCORD_REDDIT_POSTS_WEBHOOK`
- `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` — optional, not set (cannot be created right now)

State files `state_nexus.json` and `state_reddit.json` are committed by the workflow so it doesn't repeat posts. The bot only saves state when something actually changed, so the repo stays quiet between updates.

## While the PC is on (local OpenCode automations)
- "Bacon Central - r/RealmOfThrones new posts": opens https://www.reddit.com/r/RealmOfThrones/new/ in the user's real Chrome (logged-in session works where plain HTTP is blocked), posts new post links to the `#reddit-posts` webhook, remembers seen IDs in the automation state. Runs every 5 minutes while OpenCode and Chrome are open.
- The local Nexus automation is paused; GitHub Actions handles Nexus.
