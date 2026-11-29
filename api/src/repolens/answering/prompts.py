"""The fixed instruction texts sent to Claude, and the versions that identify them (design decision 14).

Every fixed text lives in `prompt_texts/`, and the prompt version hashes all of them with the tool
definitions, so no instruction can change without the version changing.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from importlib import resources
from typing import Any

_NAMES = ("answer_system", "rewrite_system", "preamble", "final_pass", "repair", "suggest_system")

PROMPTS: dict[str, str] = {
    name: resources.files(__package__)
    .joinpath("prompt_texts", f"{name}.md")
    .read_text(encoding="utf-8")
    .strip()
    for name in _NAMES
}


def version_of(value: object) -> str:
    """The first 12 hexadecimal characters of a SHA-256 over the value's canonical JSON."""
    canonical = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()[:12]


def prompt_version(tools: Sequence[Mapping[str, Any]]) -> str:
    return version_of({"prompts": PROMPTS, "tools": [dict(tool) for tool in tools]})


def fill(name: str, **values: str) -> str:
    """A prompt with its `{placeholders}` replaced, by plain replacement, so other braces stay as they are."""
    text = PROMPTS[name]
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text
