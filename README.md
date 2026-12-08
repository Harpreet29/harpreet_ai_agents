# Daily Instagram posting agents

Every morning at 7:00 IST, for each Instagram account in `agents/`: Claude writes a post -> the agent makes a Reel (or image) -> sends it to your Telegram with Post / Skip buttons -> posts to that account only if you tap Post. No reply within 3 hours = skipped.

All drafts arrive in Telegram at once, headed with the account name, so you can approve them in any order.

## Layout

```
core/                 shared engine (Telegram, Instagram, Claude, rendering). Rarely edited.
agents/
  shiv/               one folder per Instagram account
    agent.py          what this account posts (prompt, Reel days, optional look)
    backgrounds/      photos for this account's cards
    music/            audio for this account's Reels
    history.json      recent sources, so Claude doesn't repeat itself (auto-updated)
  _template/          copy this to add an account (folders starting with _ are ignored)
run_all.py            entry point used by the workflow
```

## Add a new Instagram account

1. Copy `agents/_template` to `agents/<short_name>` and edit its `agent.py` (`SECRETS`, `REEL_DAYS`, `topic()`, `generate()`).
2. Optional: add photos to `agents/<short_name>/backgrounds/` and audio to `agents/<short_name>/music/`.
3. Add three GitHub secrets (Settings -> Secrets and variables -> Actions), using the `SECRETS` name from step 1, e.g. `KRISHNA`:
   `IG_USER_ID_KRISHNA`, `IG_ACCESS_TOKEN_KRISHNA`, `HANDLE_KRISHNA`
4. Test only that account: Actions -> Daily devotional post -> Run workflow -> agents: `<short_name>`.

No workflow change is needed. The Telegram, Anthropic and Cloudinary secrets are shared by every account. The original account keeps its original secret names (`IG_USER_ID`, `IG_ACCESS_TOKEN`, `HANDLE`).

## One-time setup

1. **GitHub:** public repo (free unlimited Actions minutes).
2. **Telegram:** message @BotFather -> /newbot -> copy the token. Send any message to the bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `chat` -> `id`.
3. **Cloudinary** (free): create an account, Settings -> Upload -> add an *unsigned* upload preset.
4. **Instagram (per account):** Creator/Business account linked to a Facebook Page. At developers.facebook.com create an app (Business type) with the Instagram Graph API and a long-lived Page access token with `instagram_basic`, `instagram_content_publish`, `pages_show_list`. Note the Instagram user ID. One Meta app can serve several accounts; each account needs its own token.
5. **Anthropic:** API key from console.anthropic.com.
6. **Shared secrets:** `ANTHROPIC_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_UPLOAD_PRESET`.

## Notes

- Always check the shloka and its source before tapping Post. AI can misquote.
- Only use music you have rights to. The repo is public, so only upload files you are happy for anyone to see.
- If one account fails (missing secret, Instagram error), you get a Telegram message and the other accounts carry on.
- Scheduled runs on GitHub can start a few minutes late.
- Each account rotates through its own backgrounds/ and music/ files by day of the year (sorted by file name). Optional secrets or env: OVERLAY (0 to 1, default 0.55), MUSIC_VOLUME (default 1.0), REEL_SECONDS (default 15), WAIT_MINUTES (default 180).
- Story clips: Actions -> Make Story clips -> choose the account folder.

## Stock analysis agent (Telegram message, no Instagram)

Separate from the Instagram accounts. Weekdays at 08:45 IST it reads `skills/stock-analysis/SKILL.md`, computes indicators for the tickers in `stocks/watchlist.txt` (via Yahoo Finance), has Claude write a briefing following the skill, and sends it to your Telegram. It needs no new secrets (it uses `ANTHROPIC_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`).

- Change what the analysis covers and how it is written: edit `skills/stock-analysis/SKILL.md`.
- Change the stocks: edit `stocks/watchlist.txt` (NSE tickers end in `.NS`, BSE in `.BO`).
- Change the time: edit the cron in `.github/workflows/stocks.yml` (UTC).
- Test now: Actions -> Stock analysis -> Run workflow.
- Automated analysis from price data only; it is not financial advice. Verify before acting.
