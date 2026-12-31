# Bacon Central bots (GitHub Actions)

Every 10 minutes GitHub runs `bot.py all`:
- Nexus updates and new mods by **lLikeBacon** -> Discord webhook for `#mod-updates` in **Bacon Central**.
- New posts in **r/RealmOfThrones** -> Discord webhook for `#reddit-posts` (if Reddit API secrets are set).

Secrets to set in the repository (Settings -> Secrets and variables -> Actions):
- `NEXUS_API_KEY` – personal Nexus API key
- `DISCORD_MOD_UPDATES_WEBHOOK` – webhook URL for `#mod-updates`
- `DISCORD_REDDIT_POSTS_WEBHOOK` – webhook URL for `#reddit-posts`
- `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` – optional, for the Reddit tracker (Reddit app credentials)

State files `state_nexus.json` and `state_reddit.json` are committed by the workflow so it doesn't repeat posts.
