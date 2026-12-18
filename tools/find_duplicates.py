"""Find functions that duplicate each other by meaning, not only by text.

Reference implementation of the duplicate-function comparison in
``STANDARDS.md``: before a plan closes, the functions it added or changed are
compared with the existing ones (CODE-005), and before a new function is
written the existing ones are queried by intended behaviour (CODE-006).

Each function gets two vectors, one for its docstring and one for its body,
and the two similarities are read together:

- docstring similar, body similar: a copy;
- docstring similar, body different: the same job done two ways;
- docstring different, body similar: the same shape with a different
  purpose, or a docstring that no longer describes its code.

The source is parsed with ``ast`` and never imported or executed. The
``lexical`` backend needs only the standard library. The ``model`` backend
uses a local embedding model through ``fastembed`` (imported only when
chosen); it downloads model weights and sends no source anywhere.

    python tools/find_duplicates.py report --src-root src
    python tools/find_duplicates.py query --src-root src "parse a widget line"
"""

from __future__ import annotations

import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path

MIN_TOKENS = 12
SKIPPED_DIRECTORIES = frozenset({"__pycache__", "build", "dist", "node_modules"})
_WORD = re.compile(r"\w+")


@dataclass(frozen=True)
class Function:
    """One function or method read from a source tree.

    Attributes:
        name: Dotted name, ``package.module.Class.method``.
        path: The file it is defined in.
        line: First line of the definition.
        end: Last line of the definition.
        doc: Its docstring, empty when it has none.
        body: Its statements without the docstring or comments, in a
            normalised layout.
        tree: Label of the source tree it was read from.
    """

    name: str
    path: Path
    line: int
    end: int
    doc: str
    body: str
    tree: str

    @property
    def where(self) -> str:
        """Location as ``path:line``, for a report row."""
        return f"{self.path.as_posix()}:{self.line}"


def _warn(message: str) -> None:
    """Print a warning to stderr."""
    print(f"find_duplicates: {message}", file=sys.stderr)


def _source_files(root: Path) -> list[Path]:
    """List the Python files under ``root``, skipping build and hidden folders."""
    found = []
    for path in sorted(root.rglob("*.py")):
        parts = path.relative_to(root).parts[:-1]
        if any(part in SKIPPED_DIRECTORIES or part.startswith(".") for part in parts):
            continue
        found.append(path)
    return found


def _body_text(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """Return a function's statements as text, without its docstring."""
    statements = node.body
    if ast.get_docstring(node, clean=False) is not None:
        statements = statements[1:]
    return "\n".join(ast.unparse(statement) for statement in statements)


def _functions_of(
    module: ast.Module, prefix: str, path: Path, tree: str, min_tokens: int
) -> list[Function]:
    """Collect the functions and methods defined in one parsed module."""
    found: list[Function] = []

    def visit(nodes: list[ast.stmt], scope: str) -> None:
        for node in nodes:
            if isinstance(node, ast.ClassDef):
                visit(node.body, f"{scope}.{node.name}")
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                body = _body_text(node)
                if len(_WORD.findall(body)) < min_tokens:
                    continue
                found.append(
                    Function(
                        name=f"{scope}.{node.name}",
                        path=path,
                        line=node.lineno,
                        end=node.end_lineno or node.lineno,
                        doc=ast.get_docstring(node) or "",
                        body=body,
                        tree=tree,
                    )
                )

    visit(module.body, prefix)
    return found


def collect(root: Path, tree: str = "", min_tokens: int = MIN_TOKENS) -> list[Function]:
    """Read every function and method under a source tree.

    A file that cannot be read or parsed is skipped with a warning. A
    function whose body has fewer than ``min_tokens`` words is left out, so
    getters and thin wrappers do not fill the report. A nested function is
    part of its parent's body, not an entry of its own.

    Args:
        root: Directory to walk.
        tree: Label recorded on each function; the directory's name when
            empty.
        min_tokens: Smallest body, in words, that is kept.

    Returns:
        The functions found, in file then line order.
    """
    label = tree or root.resolve().name
    found: list[Function] = []
    for path in _source_files(root):
        try:
            module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (SyntaxError, UnicodeDecodeError, OSError, ValueError) as error:
            _warn(f"skipped {path}: {error}")
            continue
        relative = path.relative_to(root).with_suffix("")
        parts = [part for part in relative.parts if part != "__init__"]
        prefix = ".".join(parts) or label
        found.extend(_functions_of(module, prefix, path, label, min_tokens))
    return found
