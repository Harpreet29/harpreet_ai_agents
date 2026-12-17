"""Account: Shiv ji / Krishna ji / Hanuman ji daily Hindi devotional post (original account)."""
from core.llm import ask_json

# Which GitHub secrets belong to this account.
# "" = the original names (IG_USER_ID, IG_ACCESS_TOKEN, HANDLE), so nothing needs renaming.
# A new account would use e.g. "KRISHNA" -> IG_USER_ID_KRISHNA, IG_ACCESS_TOKEN_KRISHNA, HANDLE_KRISHNA.
SECRETS = ""

REEL_DAYS = {0, 1, 2, 3, 4, 5, 6}  # every day is a Reel (remove days to make them single-image posts)

# Weekday (Mon=0) -> deity. Edit freely.
DEITIES = ["Shiv ji", "Shiv ji", "Shiv ji", "Shiv ji", "Shiv ji", "Shiv ji", "Shiv ji"]

# Optional card look. Anything left out uses the defaults in core/media.py.
STYLE = {}


def topic(now):
    return DEITIES[now.weekday()]


def generate(now, recent):
    """Return a dict with: heading, shloka, source, meaning, caption, hashtags (list of 5)."""
    deity = topic(now)
    return ask_json(f"""Create today's Hindi devotional Instagram post about {deity}. Date: {now:%A, %d %B %Y}.
Rules:
- Use a well-known verse or mantra you are fully sure of (Shiv Purana) and give its exact source. If you are not sure of the exact wording, leave "shloka" empty and give only a short teaching with the general source.
- Do not reuse these recent sources: {recent}
- Write in shuddh, Sanskrit-rooted Hindi in a calm Vedic, shastric tone, like a learned pandit or kathavachak speaking (words like कल्याण, भक्ति, शांति, धर्म, कृपा). Avoid English and Urdu words. Use short sentences, with । for natural pauses. Warm and reverent. No miracle or superstition claims, no politics, no comparing religions. The image has a photo, make sure you do not write on top of the face in the image.
Return ONLY JSON with keys: heading, shloka, source, meaning, caption, hashtags.
heading: max 6 words. shloka: max 2 lines. meaning: max 35 words. caption: max 60 words, ends with a blessing or question. hashtags: list of exactly 5, mix of Hindi and English.""")
