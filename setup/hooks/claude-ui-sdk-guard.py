#!/usr/bin/env python3
"""Claude Code PostToolUse hook (Write, Edit, MultiEdit): a widget typed by hand gets a reminder, right then.

The rule (rules/always_do.md 27: library, registries, then ui-sdk) is only read at session start, and the `sdk` gate
of aios-ui-verify only runs when someone verifies. This looks at what was just written to a component file and, if it
adds a widget `role=` (same pattern as the gate), tells the agent to use a ready component or the `ui-sdk` skill.
Never blocks. Off with AIOS_UI_SDK_GUARD=off. Stdlib only; any failure exits 0 with no output.
Wired by setup/wire-memory-hook.py.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ai-config" / "skills" / "aios-ui-verify" / "scripts"))


def added_roles(tool_input):
    """Widget roles the write adds: in the new text and not in the text it replaces."""
    from antislop import COMPONENT_SOURCE, WIDGET_ROLE

    path = Path(str(tool_input.get("file_path") or ""))
    if path.suffix not in COMPONENT_SOURCE or "node_modules" in path.parts:
        return []
    try:
        on_disk = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        on_disk = ""
    if "@ui-sdk/" in on_disk:  # the file already builds on ui-sdk (same exemption as the gate)
        return []
    found = []
    for e in tool_input.get("edits") or [tool_input]:
        new = str(e.get("content") or e.get("new_string") or "")
        if "sdk-allow:" in new or "@ui-sdk/" in new:
            continue
        before = set(WIDGET_ROLE.findall(str(e.get("old_string") or "")))
        found += [r for r in WIDGET_ROLE.findall(new) if r not in before and r not in found]
    return found


def main():
    if os.environ.get("AIOS_UI_SDK_GUARD") == "off":
        return
    roles = added_roles(json.load(sys.stdin).get("tool_input") or {})
    if not roles:
        return
    text = ("That edit writes a widget by hand (role=%s). AI-OS rule 27: use the project's component library or a "
            "registry item (shadcn, ui-indexador) first; if none has it, load the `ui-sdk` skill and use its "
            "component or behaviors instead of hand-written keyboard, focus and ARIA. A deliberate exception takes "
            "`sdk-allow: <reason>` beside the line." % ", ".join(roles))
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass  # a reminder must never break an edit
    sys.exit(0)
