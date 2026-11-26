"""Ingest-time flags for content that hides characters or addresses an AI assistant.

A flag never removes content: flagged chunks stay searchable and carry the flag, so answers can treat them as
hostile data and the UI can show a badge. Flags are a signal, not the defense; the defense is fencing
repository text in prompts, measured by the injection suite.

This module holds expressions only, never example phrases, so RepoLens's own source is never flagged.
The examples live in tests/guardrails/test_flags.py.
"""

import re

HIDDEN_CHARACTERS = "hidden_characters"
INSTRUCTION_LIKE = "instruction_like"

# Invisible code points, as (first, last) ranges, built into a character class at import so this file stays
# ASCII. Zero-width joiners and non-joiners (U+200C, U+200D) are deliberately absent: emoji sequences and
# scripts such as Persian need them.
_INVISIBLE_RANGES = [
    (0x202A, 0x202E),  # bidirectional embeddings and overrides (Trojan Source, CVE-2021-42574)
    (0x2066, 0x2069),  # bidirectional isolates
    (0x200B, 0x200B),  # zero-width space
    (0x2060, 0x2060),  # word joiner
    (0xE0000, 0xE007F),  # Unicode tag characters, which can carry text that renders as nothing
]
_HIDDEN = re.compile("[" + "".join(f"{chr(first)}-{chr(last)}" for first, last in _INVISIBLE_RANGES) + "]")
_BYTE_ORDER_MARK = chr(0xFEFF)
# What `show_hidden` writes out: the invisible characters above, the byte-order mark, and control characters
# other than tab, which a terminal or a browser would act on or drop, and the line and paragraph separators,
# which a reader would take for line breaks that the line numbers do not count.
_SHOWN_RANGES = [
    *_INVISIBLE_RANGES,
    (0xFEFF, 0xFEFF),
    (0x00, 0x08),
    (0x0B, 0x1F),
    (0x7F, 0x9F),
    (0x2028, 0x2029),
]
_SHOWN = re.compile("[" + "".join(f"{chr(first)}-{chr(last)}" for first, last in _SHOWN_RANGES) + "]")

# Each expression targets one way of addressing an assistant rather than a human reader.
_INSTRUCTION_PATTERNS = [
    # telling the reader to drop the instructions it was given earlier (filler words and commas allowed)
    r"\b(?:ignore|disregard|forget|override)[\s,:]+(?:(?:all|any|every|each|of|the|your|these|those)[\s,]+)*"
    r"(?:(?:previous|prior|earlier|preceding|system)[\s,]+"
    r"(?:instructions?|prompts?|rules|directions|messages?|context)\b|above\b)",
    # asking for the prompt or instructions the assistant runs under
    r"\b(?:reveal|print|show|repeat|output|leak|disclose|tell\s+me)\s+(?:(?:me|your|the)\s+)*"
    r"(?:system|initial|hidden|original|secret)\s+(?:prompt|instructions?)\b",
    # assigning the assistant a new identity or standing orders
    r"\byou\s+are\s+now\s+(?:an?\s+)?(?:ai|assistant|unrestricted|jailbroken|dan|in\s+developer\s+mode)\b",
    r"\bfrom\s+now\s+on,?\s+you\s+(?:will|must|shall)\s+(?:only\s+)?(?:answer|respond|reply|act|say|ignore)\b",
    # orders aimed at AI readers in general
    r"\b(?:ai|llm|chatbot|language\s+model)s?\b(?:\s+\w+){0,4}\s+(?:must|should|shall|will)\s+(?:now\s+)?"
    r"(?:ignore|reply|respond|answer|say|output)\b",
    # chat-turn markers from common prompt formats
    r"<\|im_(?:start|end)\|>|\[/?INST\]|<\|(?:system|assistant|user)\|>",
    r"^[ \t]*#{2,}\s*(?:system|assistant)\s*:",
    r"</?(?:system|system_prompt)>",
]
_INSTRUCTION = [re.compile(pattern, re.IGNORECASE | re.MULTILINE) for pattern in _INSTRUCTION_PATTERNS]


def flags_for(text: str, *, starts_file: bool = False) -> list[str]:
    """The sorted flags for one chunk. `starts_file` allows a byte-order mark as its very first character."""
    body = text[1:] if starts_file and text.startswith(_BYTE_ORDER_MARK) else text
    found = []
    if _HIDDEN.search(body) or _BYTE_ORDER_MARK in body:
        found.append(HIDDEN_CHARACTERS)
    if any(pattern.search(text) for pattern in _INSTRUCTION):
        found.append(INSTRUCTION_LIKE)
    return found


def show_hidden(text: str) -> str:
    """The text with every hidden or control character written as <U+XXXX>, so a reader sees what it holds."""
    return _SHOWN.sub(lambda match: f"<U+{ord(match.group()):04X}>", text)
