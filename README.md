# Daily Hindi devotional agent

Every morning: Claude writes a Hindi post -> the agent makes a Reel (or image) -> sends it to your
Telegram with Post / Skip buttons -> posts to Instagram only if you tap Post.
Reels on Mon/Wed/Fri/Sun, single image on other days (edit REEL_DAYS and DEITIES in agent.py).
No reply within 3 hours = skipped.

## Setup
1. **GitHub:** create a PUBLIC repo (free unlimited Actions minutes). Add agent.py and requirements.txt.
   Create `.github/workflows/daily.yml` with the contents of daily.yml.
   Optional: add royalty-free .mp3 files in a `music/` folder (used quietly under the voice).
2. **Telegram:** message @BotFather -> /newbot -> copy the token. Send any message to your new bot,
   then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `chat` -> `id`.
3. **Cloudinary** (free): create an account, Settings -> Upload -> add an *unsigned* upload preset.
   Note your cloud name and the preset name.
4. **Instagram:** Creator/Business account linked to a Facebook Page. At developers.facebook.com create
   an app (Business type), add the Instagram Graph API, and generate a long-lived Page access token with
   `instagram_basic`, `instagram_content_publish`, `pages_show_list`. Note your Instagram user ID.
   While the app is in development mode you can publish to your own account.
5. **Anthropic:** create an API key at console.anthropic.com.
6. **GitHub secrets** (Settings -> Secrets and variables -> Actions): ANTHROPIC_API_KEY,
   TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, IG_USER_ID, IG_ACCESS_TOKEN, CLOUDINARY_CLOUD_NAME,
   CLOUDINARY_UPLOAD_PRESET, HANDLE (e.g. @mahadev.vani).
7. **Test:** Actions tab -> Daily devotional post -> Run workflow.

## Notes
- Always check the shloka and its source before tapping Post. AI can misquote.
- Only use music you have rights to.
- If Instagram rejects a call, the error shows in the Actions log. GRAPH_VERSION can be set via env.

## Your own backgrounds and audio
- Put photos (.jpg/.png/.webp) in a `backgrounds/` folder and audio (.mp3/.m4a/.wav) in a `music/` folder in the repo.
- Each day the agent uses the next file in each folder, cycling through them (sorted by file name).
- Audio is used on Reel days only. To make every day a Reel, set REEL_DAYS = {0,1,2,3,4,5,6} in agent.py.
- Photos are cropped to fit and darkened so text stays readable. Optional repo secrets (or env): OVERLAY (0 to 1, default 0.55) and MUSIC_VOLUME (default 0.2).
- The repo is public, so only upload files you are happy for anyone to see and that you have the rights to use.
