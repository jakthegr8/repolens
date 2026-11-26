# ADR-0004: LangGraph runs the answer loop, and the official SDK makes every model call

Status: accepted, 2026-11-26

## Context

RepoLens answers with a tool loop: the model searches and reads the index, then answers with citations that the
server validates. The loop needs:
- budgets on tool calls, time and prompt size, each ending in a final call without tools;
- one repair call when citations are invalid;
- events streamed to the browser while it runs;
- every request shaped exactly as the Claude API expects: thinking blocks passed back unchanged, cache
  breakpoints, and `tool_choice`.

The `m2-answers` design (decision 1) gives the details.

## Decision

- The loop is a LangGraph `StateGraph` with the nodes `rewrite`, `retrieve`, `model`, `tools`, `validate`,
  `repair` and `finish`. Conditional edges route between them. (Amended 2026-11-26: the budgets are checked
  inside the `model` node, and the hard stop inside each model call, rather than on edges.)
- The nodes are async, and there is no checkpointer: each question is one run.
- Nodes emit events with LangGraph's stream writer, and the endpoint reads them with
  `astream(stream_mode="custom")`.
- Every model call goes through `repolens/llm.py`, the one module that imports the official `anthropic` SDK.
- LangSmith tracing is turned off in code. Tracing is OpenTelemetry only.

## Options considered

- **A hand-written loop.** Rejected: less code today, but each stop condition would be a branch inside one
  function. In a graph, each step is a node, tested on its own and traced as its own span.
- **LangChain chat models (`langchain-anthropic`).** Rejected: the wrapper sits between RepoLens and the
  request fields the loop depends on: thinking blocks, cache markers, tool choice and stop reasons.
- **The SDK's tool runner (beta).** Rejected: it runs simple loops well, but the final pass without tools, the
  citation repair and three separate budgets fit an explicit graph better, and it is a beta dependency.
- **Claude Managed Agents.** Rejected: the tools must run in-process against the local index, and the budgets
  and the validation must be RepoLens's own tested code.
- **Microsoft Agent Framework.** Not chosen now. Its strengths are hosting on Azure AI Foundry and workflows
  shared across .NET and Python, and neither applies to a local single-user service. It is the switch named
  below.

## Consequences

- `langgraph` and `langchain-core` become dependencies, although RepoLens uses no LangChain model wrapper.
- Each stop condition is tested by driving the graph with scripted model responses through the real SDK.
- The node functions take and return plain state, so another orchestrator can host them.

## Would change if

- The deployment standardised on Azure AI Foundry agents. Microsoft Agent Framework workflows would then host
  the same node functions, behind the same event contract.
- LangGraph's streaming or async behaviour stopped fitting the event contract.

## Sources

- LangGraph streaming, including custom data from async nodes:
  https://docs.langchain.com/oss/python/langgraph/streaming
- LangGraph: https://github.com/langchain-ai/langgraph
- Anthropic Python SDK: https://github.com/anthropics/anthropic-sdk-python
- Microsoft Agent Framework overview:
  https://learn.microsoft.com/en-us/agent-framework/overview/agent-framework-overview
