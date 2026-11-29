"""The limits every answer runs within (m2-answers, proposal: Assumptions).

Every value is a design parameter, not a measurement. Tests pass smaller ones, and the graph version changes
when any of them does.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Budgets:
    tool_calls: int = 6
    tool_cutoff_s: float = 60.0  # no tool call starts after this
    hard_stop_s: float = 90.0  # the run stops and keeps what it has
    prompt_tokens: int = 60_000  # per model call, projected before each tool-enabled call
    output_tokens: int = 8_000  # per model call, thinking included
    rewrite_output_tokens: int = 300
    rewrite_chars: int = 500
    tool_result_chars: int = 12_000
    tool_timeout_s: float = 5.0
    prefetch_k: int = 8
    search_k: int = 6
    search_k_max: int = 10
    open_file_lines: int = 200
    line_chars: int = 500
    listing_entries: int = 200
    history_tokens: int = 6_000
    chars_per_token: int = 3  # a deliberate over-estimate of tokens for code
    # The questions suggested after a cited answer (follow-up-suggestions, design decisions 3 and 4).
    suggestions: int = 3
    suggestion_chars: int = 150
    suggestion_output_tokens: int = 200
    suggestion_context_chars: int = 6_000
    suggestion_timeout_s: float = 10.0
