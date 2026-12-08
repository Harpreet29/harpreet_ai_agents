"""Anthropic call shared by all agents."""
import json

from anthropic import Anthropic

from .common import MODEL


def ask_json(prompt, max_tokens=4000):
    """Send a prompt, return the first JSON object in the reply as a dict."""
    msg = Anthropic().messages.create(
        model=MODEL, max_tokens=max_tokens, messages=[{"role": "user", "content": prompt}]
    )
    text = "".join(b.text for b in msg.content if b.type == "text")
    return json.loads(text[text.index("{"): text.rindex("}") + 1])
