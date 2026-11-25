#!/usr/bin/env python3
"""Claude Code PreToolUse hook: keeps coding agents out of .env files.

Blocks (exit 2) a Read or Grep of any .env file, or a Bash command that names one, except .env.example.
Input it cannot parse is blocked too, so a broken hook fails closed instead of letting a read through.
"""

import json
import re
import sys

# A .env file as a path token (.env, .env.local, api/.env.production) but not process.env.X or os.environ.
# shortcut: a text match stops accidental reads, not a determined command (quoting tricks, globs such as
# .en?, built names); if agents ever run untrusted commands, deny file access in the sandbox instead.
ENV_FILE = re.compile(r"(?:^|(?<=[\s/'\"=<>:(]))\.env(?:\.[\w.-]+)?(?!\w)")
ALLOWED = {".env.example"}


def blocked_names(tool_name: str, tool_input: dict[str, object]) -> list[str]:
    if tool_name == "Bash":
        text = str(tool_input.get("command", ""))
    else:
        text = str(tool_input.get("file_path") or tool_input.get("path") or "")
    return sorted({name for name in ENV_FILE.findall(text) if name not in ALLOWED})


def main() -> int:
    try:
        event = json.load(sys.stdin)
        names = blocked_names(str(event["tool_name"]), dict(event.get("tool_input") or {}))
    except Exception as exc:  # fail closed: any input this hook cannot read is blocked, never allowed
        print(f"block_env_read: unreadable hook input ({exc}); blocking", file=sys.stderr)
        return 2
    if names:
        print(f"Blocked: {', '.join(names)} may hold secrets. Only .env.example may be read.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
