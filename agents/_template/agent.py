"""TEMPLATE for a new Instagram account. Folders starting with _ are ignored by the runner.

To add an account:
  1. Copy this folder:  agents/_template  ->  agents/<short_name>   (e.g. agents/krishna)
  2. Edit this file: SECRETS, REEL_DAYS, topic(), generate().
  3. Put photos in agents/<short_name>/backgrounds/ and audio in agents/<short_name>/music/ (optional).
  4. Add GitHub secrets (Settings -> Secrets and variables -> Actions):
        IG_USER_ID_<SECRETS>, IG_ACCESS_TOKEN_<SECRETS>, HANDLE_<SECRETS>
     Telegram, Anthropic and Cloudinary secrets are shared. No workflow edit needed.
  5. Test just this account: Actions -> Daily devotional post -> Run workflow -> agents: <short_name>
"""
from core.llm import ask_json

SECRETS = "CHANGE_ME"        # e.g. "KRISHNA"; must match the secret names from step 4
REEL_DAYS = {0, 2, 4, 6}     # Mon=0 ... Sun=6; other days are single-image posts

# Optional card look (fonts need the Noto family: "NotoSansDevanagari" for Hindi, "NotoSans" for English).
STYLE = {
    # "glyph": "ॐ", "font": "NotoSansDevanagari",
    # "gold": (255, 200, 90), "cream": (255, 245, 225),
    # "bg_top": (122, 28, 28), "bg_bottom": (28, 10, 20),
}


def topic(now):
    """What today's post is about. Saved in history.json."""
    return "Describe today's topic"


def generate(now, recent):
    """Return a dict with: heading, shloka, source, meaning, caption, hashtags (list of 5).
    `recent` = sources used in the last 30 posts, so you can ask Claude not to repeat them.
    Leave "shloka" / "source" empty if your account doesn't use them."""
    return ask_json(f"""Create today's Instagram post about {topic(now)}. Date: {now:%A, %d %B %Y}.
Do not reuse these recent sources: {recent}
Return ONLY JSON with keys: heading, shloka, source, meaning, caption, hashtags.
heading: max 6 words. shloka: max 2 lines (or ""). meaning: max 35 words. caption: max 60 words. hashtags: list of exactly 5.""")
