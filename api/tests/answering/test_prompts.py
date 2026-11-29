"""Prompt and graph versions are hashes of what they describe (spec: answering)."""

from dataclasses import asdict, replace
from importlib import resources

import pytest

from repolens.answering import prompts
from repolens.answering.budgets import Budgets
from repolens.answering.citations import NOT_FOUND
from repolens.answering.prompts import PROMPTS, prompt_version, version_of

TOOLS = [
    {
        "name": "search_code",
        "description": "Search the repository.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}},
    }
]


def test_versions_are_content_hashes() -> None:
    assert prompt_version(TOOLS) == prompt_version(TOOLS)
    assert len(prompt_version(TOOLS)) == 12
    assert version_of({"a": 1, "b": [2, 3]}) == version_of({"b": [2, 3], "a": 1})  # canonical JSON
    assert version_of(asdict(Budgets())) == version_of(asdict(Budgets()))


@pytest.mark.parametrize("name", sorted(PROMPTS))
def test_any_edit_changes_the_version(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    before = prompt_version(TOOLS)
    monkeypatch.setitem(prompts.PROMPTS, name, PROMPTS[name] + ".")

    assert prompt_version(TOOLS) != before


def test_tool_and_budget_edits_change_the_version() -> None:
    edited = [{**TOOLS[0], "description": "Search the repository!"}]

    assert prompt_version(edited) != prompt_version(TOOLS)
    assert version_of(asdict(replace(Budgets(), tool_calls=5))) != version_of(asdict(Budgets()))


def test_every_fixed_text_is_versioned() -> None:
    texts = resources.files("repolens.answering").joinpath("prompt_texts")
    files = {item.name.removesuffix(".md") for item in texts.iterdir()}

    assert set(PROMPTS) == {
        "answer_system",
        "rewrite_system",
        "preamble",
        "final_pass",
        "repair",
        "suggest_system",
    }
    assert files == set(PROMPTS)  # no prompt file escapes the version


def test_not_found_rule_covers_absent_features() -> None:
    """The sentence also opens a reply about a feature the code lacks, not only one about missing sources."""
    rules = [line for line in PROMPTS["answer_system"].splitlines() if NOT_FOUND in line]
    assert len(rules) == 1  # the rule quotes the sentence exactly, once
    condition, after = rules[0].split(NOT_FOUND)

    assert "does not do what the question asks" in condition
    assert "cite" in after  # evidence of the absence follows the sentence
