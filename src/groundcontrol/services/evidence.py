"""Per-file pytest execution evidence for active differential and exhaustive tests."""

from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree

from groundcontrol.ir.models import Diagnostic, SpecNode


def conformance_evidence(nodes: list[SpecNode], report: Path, root: Path) -> list[Diagnostic]:
    """Fail closed if a runner did not produce identifiable passing cases."""
    results = defaultdict(set)
    try:
        cases = ElementTree.parse(report).iter("testcase")
        for case in cases:
            if path := case.get("file"):
                tags = {child.tag for child in case}
                outcome = (
                    "FAILED"
                    if tags & {"error", "failure"}
                    else ("SKIPPED" if "skipped" in tags else "PASSED")
                )
                results[(root / path).resolve()].add(outcome)
    except (OSError, ElementTree.ParseError):
        results.clear()
    diagnostics = []
    for node in nodes:
        path = str(node.payload.get("path") or "")
        outcomes = results[(root / path).resolve()]
        if outcomes == {"PASSED"}:
            continue
        reason = "FAILED" if "FAILED" in outcomes else "SKIPPED" if outcomes else "MISSING"
        diagnostics.append(
            Diagnostic(
                code="E402",
                reason=f"CONFORMANCE_{reason}",
                location=path,
                entity_refs=[node.id],
                message=f"{node.id}: {reason.lower()} execution evidence for {path or 'unspecified test path'}.",
                suggested_action="Run all declared conformance cases with pytest and fix skips or failures.",
            )
        )
    return diagnostics
