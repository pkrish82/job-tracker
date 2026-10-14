"""Static checks for the design rules in docs/schema.md §3."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "jobtrack"
STATUS_OWNER = SRC / "services" / "events.py"


def _assigns_status(tree: ast.AST) -> list[int]:
    """Line numbers of `<anything>.status = ...` (including augmented/annotated forms)."""
    lines = []
    for node in ast.walk(tree):
        targets: list[ast.expr] = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AugAssign | ast.AnnAssign):
            targets = [node.target]
        lines += [t.lineno for t in targets if isinstance(t, ast.Attribute) and t.attr == "status"]
    return lines


def test_only_change_status_assigns_application_status() -> None:
    offenders = {
        str(path.relative_to(SRC)): lines
        for path in SRC.rglob("*.py")
        if path != STATUS_OWNER and (lines := _assigns_status(ast.parse(path.read_text())))
    }

    assert offenders == {}, "Set status only via services.events.change_status"


def test_status_owner_assigns_status() -> None:
    # Guards against the check above silently passing because the owner moved.
    assert _assigns_status(ast.parse(STATUS_OWNER.read_text()))
