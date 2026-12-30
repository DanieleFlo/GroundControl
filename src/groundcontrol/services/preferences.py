"""Rules of the agent prompts, shared by every page that edits or fills one (S021, S072)."""

from __future__ import annotations

import re

from groundcontrol.config.ui.preferences import PROMPT_DEFAULTS

_PLACEHOLDERS = ("{id}", "{title}")


def prompt_problem(text: str) -> str | None:
    """Explain why a text cannot be a prompt."""
    return None if text.strip() else "Write a prompt, or reset it to the default."


def prompt_warnings(name: str, text: str) -> list[str]:
    """Name the placeholders that are unknown or were lost. The prompt can still be stored."""
    unknown = [found for found in dict.fromkeys(re.findall(r"\{\w+\}", text)) if found not in _PLACEHOLDERS]
    missing = [known for known in _PLACEHOLDERS if known in PROMPT_DEFAULTS[name] and known not in text]
    warnings = []
    if unknown:
        verb = "is" if len(unknown) == 1 else "are"
        warnings.append(f"{', '.join(unknown)} {verb} not replaced: only {{id}} and {{title}} are.")
    if missing:
        warnings.append(f"Without {' and '.join(missing)}, the agent may not know which one you mean.")
    return warnings


def fill_prompt(text: str, entity_id: str, title: str) -> str:
    """Return what the copy buttons of `todos.js` and `flows.js` copy."""
    return text.replace("{id}", entity_id).replace("{title}", title)
