"""Questions to suggest for an index, chosen by rules over its own paths. No model is called, so they cost
nothing and work without a key (spec: ingest, "An index suggests questions from its own files")."""

import re

OVERVIEW = "What does this repository do, and where does it start?"
LIMIT = 4
# Documentation says nothing of where the code keeps a thing: `docs/api-reference.md` is not an API.
_DOCS = (".md", ".mdx", ".rst", ".txt", ".adoc")

# Each rule is a question and a pattern over a lower-cased path. A pattern matches a whole path segment, or
# the part of a name before `.`, `_` or `-`, so `author.py` is not about authentication. Order is offer order.
_SEGMENT_END = r"(?=[/._-]|$)"
RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "How does authentication work?",
        re.compile(
            r"(^|/)(auth|authn|authz|authentication|authorization|login|logout|security|sessions?|jwt|oauth2?"
            r"|passwords?)" + _SEGMENT_END
        ),
    ),
    (
        "Which API endpoints exist, and where are they defined?",
        re.compile(r"(^|/)(api|routes?|routers?|endpoints?|controllers?|views|handlers?)" + _SEGMENT_END),
    ),
    (
        "How is data stored and read?",
        re.compile(
            r"(^|/)(models?|schemas?|migrations?|alembic|db|database|crud|repositor(y|ies)|orm)"
            + _SEGMENT_END
        ),
    ),
    (
        "What do the tests cover?",
        re.compile(r"(^|/)(tests?|__tests__|spec)(/|$)|(^|/)test_[^/]+\.py$|\.(test|spec)\.[jt]sx?$"),
    ),
    (
        "How is it built and deployed?",
        re.compile(
            r"(^|/)(dockerfile|docker-compose|compose|helm|k8s|kubernetes|terraform)"
            + _SEGMENT_END
            + r"|(^|/)\.github/workflows/"
        ),
    ),
    ("How is it configured?", re.compile(r"(^|/)(config|configs|settings|conf)" + _SEGMENT_END)),
)


def suggestions(paths: list[str]) -> list[str]:
    """The overview question, then each rule's question that some path matches, in the rules' order, up to
    `LIMIT` questions in all."""
    lowered = [path.lower() for path in paths if not path.lower().endswith(_DOCS)]
    found = [question for question, pattern in RULES if any(pattern.search(path) for path in lowered)]
    return [OVERVIEW, *found][:LIMIT]
