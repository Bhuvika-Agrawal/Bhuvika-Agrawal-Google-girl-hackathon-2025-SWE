"""
Shared LLM Utilities Module
Provides OpenAI client creation and markdown fence stripping helpers.
"""

import os
import re
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")

_FENCE_BLOCK_RE = re.compile(
    r"```(?:[a-zA-Z0-9_+-]+)?\s*\n(.*?)```",
    re.DOTALL,
)


def create_openai_client() -> OpenAI:
    """Create and return an OpenAI client using OPENAI_API_KEY."""
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not set in .env file")
    return OpenAI(api_key=api_key)


def strip_markdown_fences(text: str | None) -> str:
    """
    Extract code cleanly from an LLM response, stripping markdown code fences
    even when preceded or followed by explanatory prose.
    """
    if not text:
        return ""

    stripped = text.strip()
    matches = _FENCE_BLOCK_RE.findall(stripped)
    if matches:
        # Join multiple fenced blocks if present, preserving inner code verbatim
        return "\n\n".join(match.strip("\r\n") for match in matches).strip()

    # Fallback: single-line or unmatched leading/trailing fence
    lines = stripped.splitlines()
    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()
