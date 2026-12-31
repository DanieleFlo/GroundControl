"""Read, enter and store the settings of the project configuration (S072)."""

from __future__ import annotations

import re
import shlex
from collections.abc import Iterable
from pathlib import PurePosixPath
from typing import Any, NamedTuple

from groundcontrol.config.locales.settings import (
    POLICY_WORDS,
    PROJECT_SETTINGS,
    ProjectSetting,
    SettingKind,
)
from groundcontrol.config.project import embedding as defaults
from groundcontrol.config.project.defaults import APPROVAL_MODES
from groundcontrol.ir.models import ProjectConfig
from groundcontrol.storage.repository import SpecRepository

_LISTS = (SettingKind.places, SettingKind.extensions)
_PRIVATE_FOLDERS = (".spec", ".git")


class SettingError(ValueError):
    """A change that cannot be stored, with the reason for the user."""


class StaleSettingError(SettingError):
    """A change based on a value that is no longer the stored one."""


class WeakerSettingError(SettingError):
    """A change that needs a confirmation, because it makes a check or an approval rule weaker."""


class SettingChange(NamedTuple):
    """A new value, with the value its author had seen."""

    key: str
    seen: Any
    value: Any


def _values(config: ProjectConfig) -> dict[str, Any]:
    values = config.model_dump(mode="json")
    # A category that the file does not name waits for the user, as in ApprovalService.
    values["approval_modes"] = APPROVAL_MODES | values["approval_modes"]
    return values


def _owner(values: dict[str, Any], key: str) -> tuple[dict[str, Any], str]:
    group, _, name = key.rpartition(".")
    return (values[group] if group else values), name


def setting_value(config: ProjectConfig, key: str) -> Any:
    """Return the stored value of one setting."""
    owner, name = _owner(_values(config), key)
    return owner[name]


def setting_words(setting: ProjectSetting, value: Any) -> str:
    """Say a value as the user reads it."""
    match setting.kind:
        case SettingKind.switch:
            return setting.words[value != setting.stored[0]]
        case SettingKind.policy:
            # Without a stricter rule above it, an inherited policy allows changes.
            return POLICY_WORDS.get(value, POLICY_WORDS["mutable"])
        case SettingKind.place if value == ".":
            return "Project folder"
    if setting.key == "exclusions":
        active = sum(rule["enabled"] for rule in value)
        return f"{active} active {'rule' if active == 1 else 'rules'}"
    return f"{setting_entry(setting, value)} {setting.unit}".strip() or "None"


def setting_entry(setting: ProjectSetting, value: Any) -> str:
    """Write a value as the user enters it."""
    if setting.kind == SettingKind.command:
        return shlex.join(value)
    return ", ".join(value) if setting.kind in _LISTS else str(value)


def _split_command(text: str) -> list[str]:
    # A backslash stays as typed, because it separates folders on Windows.
    words = shlex.shlex(text, posix=True, punctuation_chars=False)
    words.whitespace_split, words.escape, words.commenters = True, "", ""
    try:
        return list(words)
    except ValueError:
        raise SettingError("Close the quotation mark") from None


def _project_folder(repo: SpecRepository, text: str) -> str:
    path = repo.resolve_project_path(text)
    if path is None:
        raise SettingError(f"{text} is outside the project")
    return repo.relative_posix(path)


def _existing_place(repo: SpecRepository, text: str) -> str:
    folder = _project_folder(repo, text)
    if not (repo.project_root / folder).exists():
        raise SettingError(f"{text} does not exist in the project")
    return folder


def _own_folder(repo: SpecRepository, text: str) -> str:
    folder = _project_folder(repo, text)
    if folder == "." or folder.split("/")[0].lower() in _PRIVATE_FOLDERS:
        raise SettingError("Choose a folder of its own inside the project")
    if (repo.project_root / folder).is_file():
        raise SettingError(f"{text} is a file")
    return folder


def _extension(text: str) -> str:
    extension = f".{text.lower().removeprefix('.')}"
    if not re.fullmatch(r"\.\w+", extension):
        raise SettingError(f"{text} is not a file type")
    return extension


def parse_setting(repo: SpecRepository, key: str, entered: Any) -> Any:
    """Turn what the user entered into a value that can be stored, or say what is wrong with it."""
    setting = PROJECT_SETTINGS[key]
    if setting.kind == SettingKind.number:
        if entered is None or entered % 1 or entered < 0:
            raise SettingError("Enter a whole number")
        return int(entered)
    text = str(entered).strip()
    if setting.kind in _LISTS:
        read = _extension if setting.kind == SettingKind.extensions else lambda one: _existing_place(repo, one)
        return list(dict.fromkeys(read(one.strip()) for one in text.split(",") if one.strip()))
    if not text and not setting.optional:
        raise SettingError("Enter a value")
    match setting.kind:
        case SettingKind.command:
            return _split_command(text)
        case SettingKind.folder:
            return _own_folder(repo, text)
        case SettingKind.place:
            return _existing_place(repo, text)
    return text


def _is_weaker(setting: ProjectSetting, before: Any, after: Any) -> bool:
    if not setting.weaker:
        return False
    if setting.kind == SettingKind.policy:
        # An inherited policy is as weak as the first one.
        ranks = {policy: rank for rank, policy in enumerate(POLICY_WORDS)}
        return ranks.get(after, 0) < ranks.get(before, 0)
    if setting.kind in _LISTS:
        # A parent folder still covers the folders inside it.
        return any(not any(PurePosixPath(old).is_relative_to(new) for new in after) for old in before)
    return before == setting.stored[0] != after


def with_related_changes(repo: SpecRepository, change: SettingChange) -> list[SettingChange]:
    """Add the changes that a new embedding provider needs, because each one has its own model."""
    if change.key != "embedding.provider":
        return [change]
    current = repo.load_config().embedding
    local = change.value == defaults.LOCAL_PROVIDER
    model = defaults.LOCAL_MODEL if local else defaults.GEMINI_MODEL
    size = current.output_dimensionality
    if local and size not in defaults.LOCAL_DIMENSIONS:
        size = defaults.DIMENSIONS
    return [
        change,
        SettingChange("embedding.model", current.model, model),
        SettingChange("embedding.output_dimensionality", current.output_dimensionality, size),
    ]


def _check_together(values: dict[str, Any]) -> None:
    """Refuse values that are valid alone but not with the others."""
    if values["testing"]["timeout_seconds"] < 1:
        raise SettingError("The time limit must be at least 1 second")
    embedding = values["embedding"]
    if min(embedding["output_dimensionality"], embedding["chunk_size"]) < 1:
        raise SettingError("Enter a whole number of at least 1")
    if embedding["provider"] == defaults.LOCAL_PROVIDER:
        if embedding["model"] != defaults.LOCAL_MODEL:
            raise SettingError(f"On this computer only {defaults.LOCAL_MODEL} works")
        if embedding["output_dimensionality"] not in defaults.LOCAL_DIMENSIONS:
            sizes = ", ".join(map(str, defaults.LOCAL_DIMENSIONS))
            raise SettingError(f"The local model supports these vector sizes: {sizes}")
    if embedding["chunk_overlap"] >= embedding["chunk_size"]:
        raise SettingError("The shared text must be shorter than each part")


def change_project_settings(
    repo: SpecRepository, changes: Iterable[SettingChange], *, confirmed: bool = False
) -> None:
    """Store all changes or none, which makes a new verification necessary (THM094)."""
    with repo.exclusive():
        _change_settings(repo, changes, confirmed)


def _change_settings(repo: SpecRepository, changes: Iterable[SettingChange], confirmed: bool) -> None:
    values, weaker = _values(repo.load_config()), []
    for change in changes:
        setting = PROJECT_SETTINGS[change.key]
        if setting.kind == SettingKind.fixed:
            raise SettingError(f"{setting.name} cannot be changed here")
        owner, name = _owner(values, change.key)
        if owner[name] != change.seen:
            current = setting_words(setting, owner[name])
            raise StaleSettingError(f"Someone else changed this value to: {current}.")
        if _is_weaker(setting, change.seen, change.value):
            weaker.append(setting.weaker)
        owner[name] = change.value
    _check_together(values)
    if weaker and not confirmed:
        raise WeakerSettingError(" ".join(weaker))
    repo.save_config(ProjectConfig.model_validate(values))
