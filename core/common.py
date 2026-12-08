"""Shared helpers: environment, HTTP error handling, per-account secret lookup."""
import json
import os

E = os.environ
GRAPH = f"https://graph.facebook.com/{E.get('GRAPH_VERSION', 'v23.0')}"
MODEL = E.get("CLAUDE_MODEL", "claude-sonnet-5-5")

# Secrets every account shares (set once in GitHub).
SHARED_SECRETS = ("ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
                  "CLOUDINARY_CLOUD_NAME", "CLOUDINARY_UPLOAD_PRESET")


def load_secrets_json():
    """The workflow passes every repo secret as one JSON blob so that adding an account
    never needs a workflow edit. Copy them into the environment."""
    blob = E.get("SECRETS_JSON")
    if blob:
        for k, v in json.loads(blob).items():
            if v:
                E[k] = v


def ok(r):
    """Return JSON or raise (raise, not sys.exit, so one bad account can't stop the others)."""
    if not r.ok:
        raise RuntimeError(f"{r.url.split('?')[0]} -> {r.status_code}: {r.text[:500]}")
    return r.json()


def secret_name(suffix, key):
    """suffix '' -> IG_USER_ID (original account); suffix 'KRISHNA' -> IG_USER_ID_KRISHNA."""
    return f"{key}_{suffix}" if suffix else key
