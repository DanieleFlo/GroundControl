"""What the Lean files of a project declare, and what each declaration uses (S077)."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from groundcontrol.services.lean_source import lean_code
from groundcontrol.storage.canonical import semantic_hash

TYPES = ("inductive", "structure")
_WORDS = "theorem|lemma|def|abbrev|structure|class|inductive|instance|opaque"
_KINDS = {"lemma": "theorem", "class": "structure", "inductive": "inductive"}
_MODIFIERS = r"(?:@\[[^\]]*\]\s*|(?:private|protected|noncomputable|partial|unsafe|scoped|local)\s+)*"
_DECLARATION = re.compile(rf"^[ \t]*{_MODIFIERS}(?P<word>{_WORDS})\s+(?P<name>[^\s:({{\[⦃]+)", re.M)
_SCOPE = re.compile(r"^[ \t]*(?P<word>namespace|section|mutual|end)\b[ \t]*(?P<name>[^\s]*)", re.M)
_COMMENT_ABOVE = re.compile(r"/--((?:(?!-/)[\s\S])*)-/\s*(?:@\[[^\]]*\]\s*)*\Z")


@dataclass(frozen=True)
class Declaration:
    """A definition, type or theorem that somebody wrote in a Lean file."""

    name: str
    kind: str
    module: str
    path: str
    first_line: int  # Of its comment, or of its code when it has none.
    line: int
    last_line: int
    statement: str = ""
    comment: str = ""
    uses: tuple[str, ...] = ()
    means: tuple[str, ...] = ()  # The uses that give it its meaning. The steps of a proof do not.
    fingerprint: str = ""
    axioms: tuple[str, ...] = ()

    @property
    def is_theorem(self) -> bool:
        return self.kind == "theorem"


@dataclass(frozen=True)
class LeanData:
    """All the declarations of a project, read from the compiled files or only from the text."""

    declarations: dict[str, Declaration] = field(default_factory=dict)
    imports: dict[str, tuple[str, ...]] = field(default_factory=dict)
    axioms: tuple[str, ...] = ()
    outside: tuple[str, ...] = ()  # Files that no Lake target contains.
    toolchain: str = ""
    problem: str = ""  # Why the compiled files could not be read.

    @property
    def compiled(self) -> bool:
        return not self.problem

    @cached_property
    def used_by(self) -> dict[str, tuple[str, ...]]:
        found: dict[str, list[str]] = defaultdict(list)
        for declaration in self.declarations.values():
            for used in declaration.uses:
                found[used].append(declaration.name)
        return {name: tuple(sorted(users)) for name, users in found.items()}

    def reaches(self, names: Iterable[str]) -> set[str]:
        """Return everything that some declarations use, at any distance."""
        return _closure(names, lambda name: self.declarations[name].uses)

    def meaning(self, name: str) -> set[str]:
        """Return what a declaration rests on to say what it says, without the steps of its proof."""
        return _closure([name], lambda other: self.declarations[other].means)

    def imported(self, module: str) -> set[str]:
        """Return the modules of the project that a module imports, at any distance."""
        return _closure([module], lambda name: self.imports.get(name, ()))

    def find(self, name: str, module: str = "") -> list[Declaration]:
        """Return the declaration with a full name, or those whose name ends with a short one."""
        if exact := self.declarations.get(name):
            return [exact]
        close = [d for d in self.declarations.values() if name and d.name.endswith(f".{name}")]
        return [d for d in close if d.module == module] or close


def _closure(start: Iterable[str], following: Any) -> set[str]:
    waiting = list(start)
    first, seen = set(waiting), set()
    while waiting:
        for name in following(waiting.pop()):
            if name not in seen:
                seen.add(name)
                waiting.append(name)
    return seen - first


def _statement(code: str, is_theorem: bool) -> str:
    """Return the text of a declaration, and of a theorem only what it states."""
    lines = [line.rstrip() for line in code.strip("\n").splitlines()]
    text = "\n".join(lines).strip()
    if not is_theorem:
        return text
    depth = 0
    for at, char in enumerate(text):
        depth += (char in "([{⟨⦃") - (char in ")]}⟩⦄")
        if depth == 0 and (text.startswith(":=", at) or text.startswith("\n  |", at)):
            return text[:at].rstrip()
    return text


class _Source:
    """One Lean file, to read the text and the comment of its declarations."""

    def __init__(self, text: str) -> None:
        self.lines = text.splitlines()
        self.code = lean_code(text)

    def describe(self, first: int, last: int, is_theorem: bool) -> dict[str, Any]:
        """Return where the code starts, after its comment, what it says and the comment."""
        code = self.code.splitlines()[first - 1 : last]
        first += next((at for at, line in enumerate(code) if line.strip()), 0)
        above = _COMMENT_ABOVE.search("\n".join(self.lines[: first - 1]))
        return {
            "first_line": first - above[0].count("\n") - 1 if above else first,
            "line": first,
            "statement": _statement("\n".join(code), is_theorem),
            "comment": re.sub(r"\n[ \t]+", "\n", above[1]).strip() if above else "",
        }


def from_text(files: Mapping[str, tuple[str, str]]) -> dict[str, Declaration]:
    """Find the declarations in the text alone: names and places, not what they use."""
    found: dict[str, Declaration] = {}
    for path, (module, text) in files.items():
        source = _Source(text)
        marks = [*_SCOPE.finditer(source.code), *_DECLARATION.finditer(source.code)]
        marks.sort(key=lambda mark: mark.start())
        scopes: list[str] = []
        for mark, following in zip(marks, [*marks[1:], None], strict=False):
            word, name = mark["word"], mark["name"]
            if word == "end":
                del scopes[-1:]
            elif word in ("namespace", "section", "mutual"):
                scopes.append(name if word == "namespace" else "")
            else:
                stop = following.start() if following else len(source.code)
                first = source.code.count("\n", 0, mark.start()) + 1
                last = first + source.code[mark.start() : stop].rstrip().count("\n")
                full = ".".join([*filter(None, scopes), name])
                kind = _KINDS.get(word, word if word in ("theorem", "structure") else "definition")
                about = source.describe(first, last, kind == "theorem")
                found[full] = Declaration(full, kind, module, path, last_line=last, **about)
    return found


def _owners(constants: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Assign what Lean generates (constructors, instances, lemmas) to the declaration that caused it."""
    by_module: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for constant in constants:
        if constant["lines"]:
            by_module[constant["module"]].append(constant)
    owners: dict[str, dict[str, Any]] = {}
    for placed in by_module.values():
        # The longest range first, and a type before the instances derived on its line.
        placed.sort(key=lambda c: (c["lines"][0] - c["lines"][1], c["kind"] not in TYPES, len(c["id"])))
        roots: list[dict[str, Any]] = []
        for constant in placed:
            first, last = constant["lines"]
            around = (r for r in roots if r["lines"][0] <= first and last <= r["lines"][1])
            owner = next(around, constant)
            owners[constant["id"]] = owner
            if owner is constant:
                roots.append(constant)
    for constant in constants:
        prefix = constant["id"]
        while prefix and prefix not in owners:
            prefix = prefix.rpartition(".")[0]
        if prefix:
            owners[constant["id"]] = owners[prefix]
    return owners


def from_compiled(
    raw: Mapping[str, Any], files: Mapping[str, tuple[str, str]]
) -> dict[str, Declaration]:
    """Join what Lean says about each constant into the declarations that somebody wrote."""
    owners = _owners(raw["constants"])
    paths = {module: (path, _Source(text)) for path, (module, text) in files.items()}
    parts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for constant in sorted(raw["constants"], key=lambda c: c["id"]):
        if constant["id"] in owners:
            parts[owners[constant["id"]]["id"]].append(constant)

    def named(ids: Iterable[str], itself: str) -> tuple[str, ...]:
        return tuple(sorted({owners[i]["name"] for i in ids if i in owners} - {itself}))

    found: dict[str, Declaration] = {}
    for owner_id, constants in parts.items():
        owner = owners[owner_id]
        name, is_theorem = owner["name"], owner["kind"] == "theorem"
        # A theorem means what it states. A generated lemma adds no meaning to its definition.
        telling = [owner] if is_theorem else [c for c in constants if c["kind"] != "theorem"]
        values = () if is_theorem else (i for c in telling for i in c["value_uses"])
        path, source = paths[owner["module"]]
        first, last = owner["lines"]
        found[name] = Declaration(
            name=name,
            kind=owner["kind"],
            module=owner["module"],
            path=path,
            last_line=last,
            uses=named((i for c in constants for i in (*c["type_uses"], *c["value_uses"])), name),
            means=named([*(i for c in telling for i in c["type_uses"]), *values], name),
            fingerprint=semantic_hash(
                [(c["id"], c["type_hash"], "" if is_theorem else c["value_hash"]) for c in telling]
            )[:16],
            axioms=tuple(sorted({a for c in constants for a in c["axioms"]})),
            **source.describe(first, last, is_theorem),
        )
    return found


