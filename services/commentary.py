"""
AI commentary: calls Claude and caches the result in memory.

AI_PROVIDER selects where Claude runs:
  anthropic (default)  Anthropic API, key in ANTHROPIC_API_KEY
  foundry              Microsoft Foundry (Azure), resource in ANTHROPIC_FOUNDRY_RESOURCE
                       and key in ANTHROPIC_FOUNDRY_API_KEY
"""

import logging
import os
import threading
from datetime import datetime, timedelta

import anthropic
import pandas as pd

from prompts.commentary import SYSTEM_PROMPT, build_data_block

logger = logging.getLogger(__name__)

MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
PROVIDER = os.getenv("AI_PROVIDER", "anthropic").lower()
CACHE_TTL = timedelta(hours=int(os.getenv("COMMENTARY_CACHE_HOURS", "12")))
MAX_TOKENS = 800


class CommentaryUnavailable(RuntimeError):
    """The provider is not configured."""


class CommentaryFailed(RuntimeError):
    """The provider call failed (details are logged, not shown to users)."""


def _make_client():
    if PROVIDER == "foundry":
        resource = os.getenv("ANTHROPIC_FOUNDRY_RESOURCE")
        api_key = os.getenv("ANTHROPIC_FOUNDRY_API_KEY")
        if not (resource and api_key):
            raise CommentaryUnavailable("ANTHROPIC_FOUNDRY_RESOURCE / ANTHROPIC_FOUNDRY_API_KEY not set")
        return anthropic.AnthropicFoundry(resource=resource, api_key=api_key)
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise CommentaryUnavailable("ANTHROPIC_API_KEY not set")
    return anthropic.Anthropic()


def generate(df: pd.DataFrame, client=None) -> str:
    """One call to the model; returns the commentary text."""
    client = client or _make_client()
    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": build_data_block(df)}],
        )
    except anthropic.APIError as exc:
        logger.exception("Claude call failed (provider %s, model %s)", PROVIDER, MODEL)
        raise CommentaryFailed() from exc
    text = message.content[0].text.strip()
    usage = getattr(message, "usage", None)
    logger.info("Commentary generated (provider %s, model %s, %d chars, tokens in/out: %s/%s)",
                PROVIDER, MODEL, len(text), getattr(usage, "input_tokens", "?"),
                getattr(usage, "output_tokens", "?"))
    return text


def render_html(text: str) -> str:
    """Commentary text -> HTML sections (same markup as renderCommentary in dashboard.js).

    The model output is untrusted, so everything is escaped before the bold titles are restored.
    """
    from html import escape
    import re

    with_bold = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escape(text.strip()))
    parts = []
    for section in re.split(r"\n\n+", with_bold):
        section = section.strip()
        m = re.match(r"^<strong>(.+?)</strong>\s*\n?([\s\S]*)", section)
        if m:
            body = m.group(2).strip().replace("\n", " ")
            parts.append(f'<div class="c-section"><span class="c-section-title">{m.group(1).strip()}</span>{body}</div>')
        elif section:
            parts.append(f'<div class="c-section">{section.replace(chr(10), " ")}</div>')
    return "".join(parts)


class CommentaryCache:
    """Keeps the last commentary for CACHE_TTL; cleared whenever the data is refreshed."""

    def __init__(self):
        self._lock = threading.Lock()
        self._entry: dict | None = None

    def get_or_generate(self, df: pd.DataFrame, now: datetime | None = None) -> dict:
        now = now or datetime.now()
        with self._lock:
            entry = self._entry
        if entry and now - entry["generated_at"] < CACHE_TTL:
            return {**entry, "cached": True}

        text = generate(df)
        entry = {"text": text, "generated_at": now, "model": MODEL}
        with self._lock:
            self._entry = entry
        return {**entry, "cached": False}

    def clear(self) -> None:
        with self._lock:
            self._entry = None


cache = CommentaryCache()
