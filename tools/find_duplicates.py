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
import hashlib
import json
import math
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

MIN_TOKENS = 12
LEXICAL_BUCKETS = 512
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


class ConfigError(Exception):
    """The tool was asked for something its setup cannot do."""


class Backend(Protocol):
    """Turns texts into vectors; ``name`` keys the cache."""

    name: str

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector for each text."""
        ...


_CASE_BREAK = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def _words(text: str) -> list[str]:
    """Split text into lower-case words, breaking identifiers apart."""
    words: list[str] = []
    for token in _WORD.findall(text):
        for piece in _CASE_BREAK.sub("_", token).split("_"):
            if piece:
                words.append(piece.lower())
    return words


def _bucket(term: str) -> int:
    """Map a term to a bucket, the same way on every run and machine."""
    digest = hashlib.blake2b(term.encode("utf-8"), digest_size=4).digest()
    return int.from_bytes(digest, "big") % LEXICAL_BUCKETS


def _unit(vector: list[float]) -> list[float]:
    """Scale a vector to length one; a zero vector stays zero."""
    length = math.sqrt(sum(value * value for value in vector))
    return [value / length for value in vector] if length else vector


class LexicalBackend:
    """Vectors from hashed words and word pairs; standard library only.

    Finds texts that share vocabulary. It does not know that two different
    words mean the same thing, which is what the model backend adds.
    """

    name = "lexical"

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one unit-length vector for each text."""
        vectors = []
        for text in texts:
            words = _words(text)
            vector = [0.0] * LEXICAL_BUCKETS
            for word in words:
                vector[_bucket(word)] += 1.0
            for first, second in zip(words, words[1:], strict=False):
                vector[_bucket(f"{first} {second}")] += 1.0
            vectors.append(_unit(vector))
        return vectors


class ModelBackend:
    """Vectors from a local embedding model, run through ``fastembed``.

    The model's weights are downloaded once and cached by ``fastembed``; the
    texts are embedded on this machine.
    """

    def __init__(self, model: str) -> None:
        """Load the model.

        Args:
            model: A model name ``fastembed`` knows.

        Raises:
            ConfigError: When ``fastembed`` is not installed or does not
                know the model.
        """
        try:
            from fastembed import TextEmbedding
        except ImportError as error:
            raise ConfigError(
                "the model backend needs fastembed: pip install fastembed "
                "(or use --backend lexical)"
            ) from error
        try:
            self._model = TextEmbedding(model_name=model)
        except ValueError as error:
            raise ConfigError(
                f"fastembed does not know the model {model!r}: {error}"
            ) from error
        self.name = f"model:{model}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one unit-length vector for each text."""
        return [
            _unit([float(value) for value in vector])
            for vector in self._model.embed(texts)
        ]


class Cache:
    """Keeps vectors by backend and text, so unchanged text is not embedded again."""

    def __init__(self, path: Path | None) -> None:
        """Open the cache.

        Args:
            path: The cache file, read now when it exists; ``None`` keeps
                the cache in memory only.
        """
        self._path = path
        self._stored: dict[str, list[float]] = {}
        self._dirty = False
        if path is not None and path.is_file():
            try:
                self._stored = json.loads(path.read_text(encoding="utf-8"))
            except (ValueError, OSError) as error:
                _warn(f"ignored the cache {path}: {error}")

    @staticmethod
    def _key(backend: Backend, text: str) -> str:
        """Return the cache key of a text under a backend."""
        return hashlib.sha256(f"{backend.name}\0{text}".encode()).hexdigest()

    def vectors(self, backend: Backend, texts: list[str]) -> list[list[float]]:
        """Return the vector of each text, embedding only the ones not held.

        An empty text gets a zero vector without asking the backend.
        """
        keys = [self._key(backend, text) for text in texts]
        missing: dict[str, str] = {}
        for key, text in zip(keys, texts, strict=True):
            if text.strip() and key not in self._stored:
                missing[key] = text
        if missing:
            embedded = backend.embed(list(missing.values()))
            self._stored.update(zip(missing, embedded, strict=True))
            self._dirty = True
        held = [self._stored.get(key) for key in keys]
        width = next((len(vector) for vector in held if vector), 0)
        return [vector or [0.0] * width for vector in held]

    def save(self) -> None:
        """Write the cache file when anything new was embedded."""
        if self._path is not None and self._dirty:
            self._path.write_text(json.dumps(self._stored), encoding="utf-8")
            self._dirty = False


def _similarity_plain(vectors: list[list[float]]) -> list[list[float]]:
    """Cosine similarity of every pair of vectors, in plain Python."""
    units = [_unit(vector) for vector in vectors]
    size = len(units)
    matrix = [[0.0] * size for _ in range(size)]
    for row in range(size):
        for column in range(row, size):
            score = sum(a * b for a, b in zip(units[row], units[column], strict=True))
            matrix[row][column] = matrix[column][row] = score
    return matrix


def similarity(vectors: list[list[float]]) -> Sequence[Sequence[float]]:
    """Return the cosine similarity of every pair of vectors.

    Uses numpy when it is installed, which matters above a few hundred
    functions, and plain Python otherwise. A zero vector scores 0 against
    everything, itself included.

    Returns:
        A square matrix read as ``matrix[row][column]``: a numpy array with
        numpy, nested lists without.
    """
    if not vectors:
        return []
    try:
        import numpy
    except ImportError:
        return _similarity_plain(vectors)
    array = numpy.asarray(vectors, dtype=float)
    lengths = numpy.linalg.norm(array, axis=1, keepdims=True)
    lengths[lengths == 0] = 1.0
    array = array / lengths
    return array @ array.T
