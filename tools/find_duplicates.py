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

import argparse
import ast
import hashlib
import json
import math
import re
import subprocess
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
        if path.is_dir():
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
                if node.name.startswith("__") and node.name.endswith("__"):
                    continue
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


def collect(
    root: Path,
    tree: str = "",
    min_tokens: int = MIN_TOKENS,
    skipped: list[Path] | None = None,
) -> list[Function]:
    """Read every function and method under a source tree.

    A file that cannot be read, parsed or walked is skipped with a warning;
    a byte-order mark is accepted. A
    function whose body has fewer than ``min_tokens`` words is left out, so
    getters and thin wrappers do not fill the report. Special methods such
    as ``__init__`` are left out: their docstrings and shapes resemble each
    other without being duplicates. A nested function is part of its
    parent's body, not an entry of its own.

    Args:
        root: Directory to walk.
        tree: Label recorded on each function; the directory's name when
            empty.
        min_tokens: Smallest body, in words, that is kept.
        skipped: When given, every file that was skipped is appended to
            it, so a caller that must compare the whole tree can tell.

    Returns:
        The functions found, in file then line order.
    """
    label = tree or root.resolve().name
    found: list[Function] = []
    for path in _source_files(root):
        relative = path.relative_to(root).with_suffix("")
        parts = [part for part in relative.parts if part != "__init__"]
        prefix = ".".join(parts) or label
        try:
            source = path.read_text(encoding="utf-8-sig")
            module = ast.parse(source, filename=str(path))
            functions = _functions_of(module, prefix, path, label, min_tokens)
        except (
            SyntaxError,
            UnicodeDecodeError,
            OSError,
            ValueError,
            RecursionError,
            MemoryError,
        ) as error:
            # RecursionError and MemoryError come from source nested too
            # deeply to parse or to walk; their messages can be empty.
            _warn(f"skipped {path}: {error or type(error).__name__}")
            if skipped is not None:
                skipped.append(path)
            continue
        found.extend(functions)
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


# Minimums as (docstring, body). Every backend and model scores on its own
# scale: a general text model places most code within a narrow band near the
# top, so its minimums sit higher than a code-trained model's. Each pair was
# set from a trial on a project of about 800 functions, where it gave a
# report short enough to read in one sitting. A model not listed here uses
# MODEL_MINIMUMS and wants its own values (--doc-min, --body-min).
DOC_MIN = 0.80
BODY_MIN = 0.85
DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
CODE_MODEL = "jinaai/jina-embeddings-v2-base-code"
MODEL_MINIMUMS = (0.90, 0.95)
MINIMUMS_BY_MODEL = {DEFAULT_MODEL: MODEL_MINIMUMS, CODE_MODEL: (0.85, 0.90)}
COPY = "copy"
SAME_JOB = "same job, two ways"
SAME_SHAPE = "same shape, different purpose"
CACHE_NAME = ".find_duplicates_cache.json"


@dataclass(frozen=True)
class Pair:
    """Two functions the comparison reports together.

    Attributes:
        a: The first function.
        b: The second function.
        doc: Similarity of the docstrings; ``None`` when either function
            has none.
        body: Similarity of the bodies.
        reading: What the two scores together suggest.
    """

    a: Function
    b: Function
    doc: float | None
    body: float
    reading: str

    @property
    def rank(self) -> float:
        """The larger of the two scores, which orders pairs of one reading."""
        return max(self.doc or 0.0, self.body)


def key(function: Function) -> str:
    """Return a function's identity across trees, ``tree:name``."""
    return f"{function.tree}:{function.name}"


def identities(functions: list[Function]) -> list[str]:
    """Name each function so that a recorded pair can refer to it.

    The name is the dotted name. Where one dotted name occurs more than once
    among the functions given (a property's getter and setter, a
    redefinition), the occurrences are taken in file and line order and the
    second onward are numbered: ``m.Box.width``, ``m.Box.width#2``. The name
    does not hold a line number, so it survives a move within a file.

    Args:
        functions: The functions of one source tree.

    Returns:
        One name for each function, in the order given.
    """
    places: dict[str, list[int]] = {}
    for index, function in enumerate(functions):
        places.setdefault(function.name, []).append(index)
    names = [function.name for function in functions]
    for name, indexes in places.items():
        if len(indexes) == 1:
            continue
        indexes.sort(
            key=lambda index: (functions[index].path.as_posix(), functions[index].line)
        )
        for number, index in enumerate(indexes[1:], start=2):
            names[index] = f"{name}#{number}"
    return names


SCORE_PLACES = 6
"""Decimal places a score is rounded to before it meets a minimum.

Two ways of computing the same similarity (with and without numpy) differ in
the last bits; rounding makes a pair at a minimum reported by both or by
neither."""


def reading(
    doc: float | None, body: float, doc_min: float, body_min: float
) -> str | None:
    """Say what a pair's two scores suggest, or ``None`` when nothing.

    Args:
        doc: Docstring similarity, ``None`` when a docstring is missing.
        body: Body similarity.
        doc_min: Score from which docstrings count as similar.
        body_min: Score from which bodies count as similar.
    """
    doc_similar = doc is not None and round(doc, SCORE_PLACES) >= doc_min
    body_similar = round(body, SCORE_PLACES) >= body_min
    if doc_similar and body_similar:
        return COPY
    if doc_similar:
        return SAME_JOB
    if body_similar:
        return SAME_SHAPE
    return None


def _candidates(
    docs: Sequence[Sequence[float]],
    bodies: Sequence[Sequence[float]],
    doc_min: float,
    body_min: float,
    size: int,
) -> list[tuple[int, int]]:
    """List the index pairs whose docstring or body score reaches its minimum."""
    if hasattr(docs, "shape"):
        import numpy

        hits = numpy.triu(
            (numpy.round(docs, SCORE_PLACES) >= doc_min)
            | (numpy.round(bodies, SCORE_PLACES) >= body_min),
            1,
        )
        return [(int(row), int(column)) for row, column in numpy.argwhere(hits)]
    return [
        (row, column)
        for row in range(size)
        for column in range(row + 1, size)
        if round(docs[row][column], SCORE_PLACES) >= doc_min
        or round(bodies[row][column], SCORE_PLACES) >= body_min
    ]


def _calls(caller: Function, callee: Function) -> bool:
    """Say whether one function's body calls something named like the other."""
    name = callee.name.rsplit(".", 1)[-1]
    return re.search(rf"\b{re.escape(name)}\(", caller.body) is not None


def pairs(
    functions: list[Function],
    backend: Backend,
    cache: Cache,
    doc_min: float = DOC_MIN,
    body_min: float = BODY_MIN,
    focus: set[str] | None = None,
) -> list[Pair]:
    """Compare every function with every other and return the reported pairs.

    Args:
        functions: The functions to compare.
        backend: What turns text into vectors.
        cache: Where vectors are kept.
        doc_min: Score from which docstrings count as similar.
        body_min: Score from which bodies count as similar.
        focus: Keys (see ``key``) of the functions under review. When
            given, a pair is reported only if one of its functions is in
            it: the functions a change touched, or the project's own
            functions when other trees are compared as well.

    A pair whose docstrings alone are similar is dropped when one function
    calls the other: a wrapper shares its docstring with what it wraps.

    Returns:
        The pairs: copies first, then the same job done two ways, then the
        same shape; within each, highest score first.
    """
    docs = similarity(cache.vectors(backend, [function.doc for function in functions]))
    bodies = similarity(
        cache.vectors(backend, [function.body for function in functions])
    )
    found = []
    for row, column in _candidates(docs, bodies, doc_min, body_min, len(functions)):
        first, second = functions[row], functions[column]
        if focus is not None and key(first) not in focus and key(second) not in focus:
            continue
        doc = float(docs[row][column]) if first.doc and second.doc else None
        body = float(bodies[row][column])
        what = reading(doc, body, doc_min, body_min)
        if what == SAME_JOB and (_calls(first, second) or _calls(second, first)):
            continue
        if what is not None:
            found.append(Pair(first, second, doc, body, what))
    order = (COPY, SAME_JOB, SAME_SHAPE)
    return sorted(
        found,
        key=lambda pair: (
            order.index(pair.reading),
            -pair.rank,
            pair.a.name,
            pair.b.name,
        ),
    )


PAIRS_NAME = "duplicate-pairs.txt"
REPORTED = "reported"
BY_HAND = "by-hand"
_HEADER = re.compile(r"^(doc-min|body-min|min-tokens)\s*:\s*(.*)$")


@dataclass(frozen=True)
class Entry:
    """One pair with a recorded disposition.

    Attributes:
        kind: ``reported`` for a pair the comparison reports, ``by-hand``
            for one a person found that it does not.
        first: The name (see ``identities``) that sorts first.
        second: The other name.
        reason: Why the two are not merged; empty until it is written.
    """

    kind: str
    first: str
    second: str
    reason: str


@dataclass
class Recorded:
    """What a recorded-pairs file holds.

    Attributes:
        doc_min: Score from which docstrings count as similar.
        body_min: Score from which bodies count as similar.
        min_tokens: Smallest body, in words, that is compared.
        entries: The recorded pairs.
        preamble: The comment lines, kept when the file is rewritten.
    """

    doc_min: float
    body_min: float
    min_tokens: int
    entries: list[Entry]
    preamble: list[str]


def _header_value(name: str, text: str, where: str) -> float | int:
    """Read one header value, or raise ``ConfigError`` naming the line."""
    try:
        if name == "min-tokens":
            count = int(text)
            if count < 1:
                raise ValueError
            return count
        value = float(text)
        if not 0.0 <= value <= 1.0:
            raise ValueError
        return value
    except ValueError:
        wanted = (
            "a whole number, 1 or more"
            if name == "min-tokens"
            else "a number from 0 to 1"
        )
        raise ConfigError(f"{where}: {name} takes {wanted}, not {text!r}") from None


def _entry(line: str, where: str) -> Entry:
    """Read one entry line, or raise ``ConfigError`` naming the line."""
    parts = [part.strip() for part in line.split("|", 3)]
    if len(parts) < 3:
        raise ConfigError(
            f"{where}: an entry is 'kind | name | name | reason', not {line!r}"
        )
    kind, one, two = parts[:3]
    reason = parts[3] if len(parts) == 4 else ""
    if kind not in (REPORTED, BY_HAND):
        raise ConfigError(
            f"{where}: an entry starts with {REPORTED!r} or {BY_HAND!r}, not {kind!r}"
        )
    for name in (one, two):
        if not name or any(character.isspace() for character in name):
            raise ConfigError(
                f"{where}: a function name is not empty and holds no space: {name!r}"
            )
    if one == two:
        raise ConfigError(f"{where}: an entry names two functions, not {one!r} twice")
    first, second = sorted((one, two))
    return Entry(kind, first, second, reason)


def read_recorded(path: Path) -> Recorded:
    """Read a recorded-pairs file.

    The file is UTF-8, with or without a byte-order mark and with any line
    endings. A line starting with ``#`` is a comment and is allowed only
    above the first entry. Three header lines, ``doc-min``, ``body-min`` and
    ``min-tokens``, come before the first entry. An entry is
    ``kind | name | name | reason``; the reason may be empty and may hold a
    bar.

    The entries are returned in name order whatever their order in the
    file, so a file reads the same before and after it is rewritten.

    Raises:
        ConfigError: When the file cannot be read or a line is not
            understood; the message names the file and the line.
    """
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise ConfigError(f"{path}: cannot be read: {error}") from error
    header: dict[str, float | int] = {}
    entries: list[Entry] = []
    preamble: list[str] = []
    seen: dict[tuple[str, str], int] = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        where = f"{path}, line {number}"
        if not line:
            continue
        if line.startswith("#"):
            if entries:
                raise ConfigError(
                    f"{where}: a comment is allowed only above the first entry"
                )
            preamble.append(line)
            continue
        if "|" in line:
            if len(header) < 3:
                raise ConfigError(
                    f"{where}: doc-min, body-min and min-tokens come before "
                    "the first entry"
                )
            entry = _entry(line, where)
            names = (entry.first, entry.second)
            if names in seen:
                raise ConfigError(
                    f"{where}: this pair is already recorded on line {seen[names]}"
                )
            seen[names] = number
            entries.append(entry)
            continue
        match = _HEADER.match(line)
        if match is None:
            raise ConfigError(
                f"{where}: not a comment, a header line or an entry: {line!r}"
            )
        name = match.group(1)
        if name in header:
            raise ConfigError(f"{where}: {name} is given twice")
        if entries:
            raise ConfigError(f"{where}: {name} comes before the first entry")
        header[name] = _header_value(name, match.group(2).strip(), where)
    missing = [
        name for name in ("doc-min", "body-min", "min-tokens") if name not in header
    ]
    if missing:
        raise ConfigError(f"{path}: no {', '.join(missing)} line")
    return Recorded(
        doc_min=float(header["doc-min"]),
        body_min=float(header["body-min"]),
        min_tokens=int(header["min-tokens"]),
        entries=sorted(entries, key=lambda entry: (entry.first, entry.second)),
        preamble=preamble,
    )


def _minimum(value: float) -> str:
    """Write a minimum with two decimals when that loses nothing."""
    short = f"{value:.2f}"
    return short if float(short) == value else repr(value)


def write_recorded(path: Path, recorded: Recorded) -> None:
    """Write a recorded-pairs file, entries sorted by their two names.

    The same decisions always give the same bytes: comments first, the three
    header lines, then the entries in name order, UTF-8 with LF endings.

    Raises:
        ConfigError: When the file cannot be written.
    """
    lines = [
        *recorded.preamble,
        f"doc-min: {_minimum(recorded.doc_min)}",
        f"body-min: {_minimum(recorded.body_min)}",
        f"min-tokens: {recorded.min_tokens}",
        "",
    ]
    for entry in sorted(
        recorded.entries, key=lambda entry: (entry.first, entry.second)
    ):
        line = f"{entry.kind} | {entry.first} | {entry.second} | {entry.reason}"
        lines.append(line.rstrip())
    try:
        path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    except OSError as error:
        raise ConfigError(f"{path}: cannot be written: {error}") from error


def _git(folder: Path, *arguments: str) -> str:
    """Run git in a folder and return its output.

    A diff can carry bytes of any file in the repository, so output that is
    not UTF-8 is read with the offending bytes replaced.

    Raises:
        ConfigError: When git is missing or reports an error.
    """
    try:
        done = subprocess.run(
            ["git", "-C", str(folder), *arguments],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as error:
        raise ConfigError(f"git could not be run: {error}") from error
    if done.returncode != 0:
        raise ConfigError(f"git {' '.join(arguments)}: {done.stderr.strip()}")
    return done.stdout


_HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


def changed_names(repo: Path, git_range: str, functions: list[Function]) -> set[str]:
    """Return the keys of the functions a git range touched.

    A function counts as touched when a changed line of the range's diff
    falls within its definition as it stands now.

    Args:
        repo: A folder inside the repository.
        git_range: What ``git diff`` is given, such as ``main...HEAD``.
        functions: The functions to choose from.

    Raises:
        ConfigError: When ``repo`` is not in a repository or git rejects
            the range.
    """
    top = Path(_git(repo, "rev-parse", "--show-toplevel").strip()).resolve()
    touched: dict[str, list[tuple[int, int]]] = {}
    current = ""
    for line in _git(repo, "diff", "-U0", "--no-color", git_range, "--").splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else ""
        elif current and (hunk := _HUNK.match(line)):
            start = int(hunk.group(1))
            count = int(hunk.group(2)) if hunk.group(2) is not None else 1
            touched.setdefault(current, []).append((start, start + max(count, 1) - 1))
    names = set()
    for function in functions:
        try:
            relative = function.path.resolve().relative_to(top).as_posix()
        except ValueError:
            continue
        for start, end in touched.get(relative, []):
            if start <= function.end and end >= function.line:
                names.add(key(function))
                break
    return names


def _score(value: float | None) -> str:
    """Format a score for a report row."""
    return "-" if value is None else f"{value:.2f}"


def render(
    pairs: list[Pair], doc_min: float, body_min: float, compared: int = 0
) -> str:
    """Render the reported pairs as a Markdown report.

    Args:
        pairs: The pairs, in the order to list them.
        doc_min: The docstring minimum the comparison used.
        body_min: The body minimum the comparison used.
        compared: How many functions were compared.
    """
    labelled = (
        len({function.tree for pair in pairs for function in (pair.a, pair.b)}) > 1
    )

    def cell(function: Function) -> str:
        tree = f" [{function.tree}]" if labelled else ""
        return f"`{function.name}`{tree} {function.where}"

    lines = [
        "# Duplicate-function report",
        "",
        f"{compared} functions compared; docstring minimum {doc_min:.2f}, "
        f"body minimum {body_min:.2f}; {len(pairs)} pairs reported.",
        "",
    ]
    if not pairs:
        lines.append("No pairs reported.")
        return "\n".join(lines) + "\n"
    lines += [
        f"- **{COPY}**: docstrings and bodies both similar.",
        f"- **{SAME_JOB}**: docstrings similar, bodies different.",
        f"- **{SAME_SHAPE}**: bodies similar, docstrings different or missing; "
        "check that each docstring still describes its code.",
        "",
        "Each pair is merged, or recorded as a deliberate exception with its reason.",
        "",
        "| # | Reading | Docstring | Body | First | Second |",
        "|---|---|---|---|---|---|",
    ]
    for number, pair in enumerate(pairs, start=1):
        lines.append(
            f"| {number} | {pair.reading} | {_score(pair.doc)} | {_score(pair.body)} "
            f"| {cell(pair.a)} | {cell(pair.b)} |"
        )
    return "\n".join(lines) + "\n"


def nearest(
    text: str, functions: list[Function], backend: Backend, cache: Cache, top: int = 10
) -> list[tuple[Function, float]]:
    """Return the functions closest to a description, best first.

    Each function is scored by the better of its docstring and its body
    against the text.

    Args:
        text: What the wanted function does, in plain words or as code.
        functions: The functions to search.
        backend: What turns text into vectors.
        cache: Where vectors are kept.
        top: How many to return.
    """
    wanted = cache.vectors(backend, [text])[0]
    docs = cache.vectors(backend, [function.doc for function in functions])
    bodies = cache.vectors(backend, [function.body for function in functions])
    scored = []
    for function, doc, body in zip(functions, docs, bodies, strict=True):
        best = max(
            sum(a * b for a, b in zip(wanted, doc, strict=False)),
            sum(a * b for a, b in zip(wanted, body, strict=False)),
        )
        scored.append((function, best))
    scored.sort(key=lambda item: (-item[1], item[0].name))
    return scored[:top]


def _parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument(
        "--src-root", type=Path, required=True, help="the project's source tree"
    )
    shared.add_argument(
        "--also",
        type=Path,
        action="append",
        default=[],
        metavar="DIR",
        help="another source tree to compare against, such as a shared library (repeatable)",
    )
    shared.add_argument("--backend", choices=("lexical", "model"), default="lexical")
    shared.add_argument(
        "--model", default=DEFAULT_MODEL, help="model name for --backend model"
    )
    shared.add_argument("--min-tokens", type=int, default=MIN_TOKENS)
    shared.add_argument(
        "--cache", type=Path, help=f"vector cache file (default {CACHE_NAME})"
    )
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    report = commands.add_parser(
        "report", parents=[shared], help="list candidate duplicate pairs"
    )
    report.add_argument(
        "--changed",
        metavar="RANGE",
        help="report only pairs touching a function this git range changed, e.g. main...HEAD",
    )
    report.add_argument("--doc-min", type=float, default=None)
    report.add_argument("--body-min", type=float, default=None)
    report.add_argument(
        "--out", type=Path, help="write the report here instead of stdout"
    )
    query = commands.add_parser(
        "query", parents=[shared], help="find functions by description"
    )
    query.add_argument("--top", type=int, default=10)
    query.add_argument("text")
    check = commands.add_parser(
        "check",
        help="fail when a reported pair has no recorded disposition (for CI)",
    )
    check.add_argument(
        "--src-root", type=Path, required=True, help="the project's source tree"
    )
    check.add_argument(
        "--pairs",
        type=Path,
        help=f"the recorded-pairs file (default {PAIRS_NAME} in the working directory)",
    )
    check.add_argument(
        "--add",
        action="store_true",
        help="add each unrecorded pair to the file with an empty reason",
    )
    return parser


def _setup(options: argparse.Namespace) -> tuple[list[Function], Backend, Cache]:
    """Read the trees and open the backend and cache the options ask for."""
    if not options.src_root.is_dir():
        raise ConfigError(f"--src-root is not a folder: {options.src_root}")
    functions = collect(options.src_root, min_tokens=options.min_tokens)
    for extra in options.also:
        if not extra.is_dir():
            raise ConfigError(f"--also is not a folder: {extra}")
        functions += collect(extra, min_tokens=options.min_tokens)
    if options.backend == "model":
        backend: Backend = ModelBackend(options.model)
        cache = Cache(options.cache or options.src_root / CACHE_NAME)
    else:
        backend = LexicalBackend()
        cache = Cache(options.cache)
    return functions, backend, cache


def minimums(backend: str, model: str) -> tuple[float, float]:
    """Return the default docstring and body minimums for a backend.

    Args:
        backend: ``lexical`` or ``model``.
        model: The model name, read only for the ``model`` backend.
    """
    if backend == "lexical":
        return DOC_MIN, BODY_MIN
    return MINIMUMS_BY_MODEL.get(model, MODEL_MINIMUMS)


def _report(options: argparse.Namespace) -> int:
    """Run the ``report`` command."""
    functions, backend, cache = _setup(options)
    home = collect(options.src_root, min_tokens=options.min_tokens)
    focus = {key(function) for function in home} if options.also else None
    if options.changed:
        focus = changed_names(options.src_root, options.changed, home)
    doc_min, body_min = minimums(options.backend, options.model)
    doc_min = options.doc_min if options.doc_min is not None else doc_min
    body_min = options.body_min if options.body_min is not None else body_min
    found = pairs(functions, backend, cache, doc_min, body_min, focus)
    cache.save()
    text = render(found, doc_min, body_min, compared=len(functions))
    if options.out:
        options.out.write_text(text, encoding="utf-8")
        print(f"{len(found)} pairs written to {options.out}")
    else:
        sys.stdout.write(text)
    return 0


def _query(options: argparse.Namespace) -> int:
    """Run the ``query`` command."""
    functions, backend, cache = _setup(options)
    found = nearest(options.text, functions, backend, cache, options.top)
    cache.save()
    for function, score in found:
        summary = function.doc.splitlines()[0] if function.doc else "(no docstring)"
        print(f"{score:.2f}  {function.name}  {function.where}  {summary}")
    if not found:
        print("No functions found.")
    return 0


@dataclass
class Verdict:
    """What comparing the reported pairs with the recorded ones found.

    Attributes:
        unrecorded: Reported pairs with no entry.
        no_reason: Entries whose reason is empty.
        vanished: Entries naming a function that does not exist.
        no_longer_reported: ``reported`` entries whose functions both exist
            and whose pair the comparison no longer reports.
    """

    unrecorded: list[Pair]
    no_reason: list[Entry]
    vanished: list[Entry]
    no_longer_reported: list[Entry]

    @property
    def failed(self) -> bool:
        """Whether a disposition is missing or names nothing."""
        return bool(self.unrecorded or self.no_reason or self.vanished)


def _pair_names(pair: Pair, names: dict[int, str]) -> tuple[str, str]:
    """Return a pair's two function names in sorted order."""
    first, second = sorted((names[id(pair.a)], names[id(pair.b)]))
    return first, second


def examine(
    functions: list[Function], found: list[Pair], recorded: Recorded
) -> Verdict:
    """Compare the pairs the comparison reports with the recorded ones.

    An entry that names a function that does not exist is listed as vanished
    and nowhere else: it names nothing, so nothing more can be said of it. A
    ``by-hand`` entry is never listed as no longer reported, since the
    comparison was never expected to report it.

    Args:
        functions: The functions of the tree, as ``collect`` returned them.
        found: The pairs ``pairs`` reported for those functions.
        recorded: The recorded-pairs file.
    """
    names = dict(zip(map(id, functions), identities(functions), strict=True))
    existing = set(names.values())
    reported = {_pair_names(pair, names): pair for pair in found}
    entered = {(entry.first, entry.second) for entry in recorded.entries}
    verdict = Verdict(
        unrecorded=[
            pair for pair_names, pair in reported.items() if pair_names not in entered
        ],
        no_reason=[],
        vanished=[],
        no_longer_reported=[],
    )
    for entry in recorded.entries:
        if entry.first not in existing or entry.second not in existing:
            verdict.vanished.append(entry)
            continue
        if not entry.reason:
            verdict.no_reason.append(entry)
        if entry.kind == REPORTED and (entry.first, entry.second) not in reported:
            verdict.no_longer_reported.append(entry)
    return verdict


_NEW_FILE = [
    "# Duplicate-function pairs with a recorded disposition.",
    "# kind | name | name | reason",
    "#   reported: a pair the comparison reports.",
    "#   by-hand:  a pair found by reading, which the comparison does not report.",
    "# A reason says why the two are not merged. Comments stay above the entries.",
]


def _entry_line(entry: Entry) -> str:
    """Show an entry as its line in the file."""
    return f"{entry.kind} | {entry.first} | {entry.second} | {entry.reason}".rstrip()


def _check(options: argparse.Namespace) -> int:
    """Run the ``check`` command.

    Returns:
        ``0`` when every reported pair has a recorded disposition; ``1``
        when a pair is unrecorded, an entry has no reason, or an entry names
        a function that does not exist.

    Raises:
        ConfigError: When the tree could not be compared whole or the
            recorded-pairs file cannot be used.
    """
    if not options.src_root.is_dir():
        raise ConfigError(f"--src-root is not a folder: {options.src_root}")
    path: Path = options.pairs or Path(PAIRS_NAME)
    if path.exists() or path.is_symlink():
        recorded = read_recorded(path)
    elif options.add:
        recorded = Recorded(DOC_MIN, BODY_MIN, MIN_TOKENS, [], list(_NEW_FILE))
    else:
        raise ConfigError(
            f"{path}: no recorded-pairs file; run 'check --add' once to create it"
        )
    skipped: list[Path] = []
    functions = collect(
        options.src_root, min_tokens=recorded.min_tokens, skipped=skipped
    )
    if skipped:
        listed = ", ".join(str(file) for file in skipped)
        raise ConfigError(
            f"{len(skipped)} source file(s) could not be read or parsed: {listed}. "
            "check compares the whole tree; run it with an interpreter that can "
            "parse these files"
        )
    names = dict(zip(map(id, functions), identities(functions), strict=True))
    unusable = sorted(
        {
            str(function.path)
            for function in functions
            if any(c.isspace() or c == "|" for c in names[id(function)])
        }
    )
    if unusable:
        raise ConfigError(
            "a function is named from its file's path, and a name holding a space "
            "or a bar cannot be written in the recorded-pairs file; rename: "
            + ", ".join(unusable)
        )
    found = pairs(
        functions, LexicalBackend(), Cache(None), recorded.doc_min, recorded.body_min
    )
    verdict = examine(functions, found, recorded)
    if options.add:
        added = [
            Entry(REPORTED, *_pair_names(pair, names), "")
            for pair in verdict.unrecorded
        ]
        if added or not path.exists():
            recorded.entries = recorded.entries + added
            write_recorded(path, recorded)
        print(f"{len(added)} added to {path}; write a reason on each new line.")
        verdict = examine(functions, found, recorded)
    if verdict.unrecorded:
        sys.stdout.write(
            render(
                verdict.unrecorded,
                recorded.doc_min,
                recorded.body_min,
                compared=len(functions),
            )
        )
        print(
            f"\nNot recorded in {path}. Merge each pair, or add its line with a reason:\n"
        )
        for pair in verdict.unrecorded:
            print(_entry_line(Entry(REPORTED, *_pair_names(pair, names), "")))
        print()
    if verdict.no_reason:
        print("Recorded without a reason:\n")
        for entry in verdict.no_reason:
            print(_entry_line(entry))
        print()
    if verdict.vanished:
        print("Recorded, but naming a function that does not exist; remove the line:\n")
        for entry in verdict.vanished:
            gone = [
                name
                for name in (entry.first, entry.second)
                if name not in names.values()
            ]
            print(f"{_entry_line(entry)}    (no function {', '.join(gone)})")
        print()
    if verdict.no_longer_reported:
        print(
            "Note: recorded as reported, but the comparison no longer reports "
            "these; remove a line once it is no longer wanted:\n"
        )
        for entry in verdict.no_longer_reported:
            print(_entry_line(entry))
        print()
    print(
        f"check: {len(verdict.unrecorded)} unrecorded, "
        f"{len(verdict.no_reason)} without a reason, "
        f"{len(verdict.vanished)} naming nothing, "
        f"{len(verdict.no_longer_reported)} no longer reported: "
        f"{'failed' if verdict.failed else 'passed'}"
    )
    return 1 if verdict.failed else 0


def main(argv: list[str] | None = None) -> int:
    """Run the command line.

    Returns:
        ``0`` when the report or answer was produced, whatever it lists, or
        when ``check`` found every reported pair recorded; ``1`` when
        ``check`` found a disposition missing; ``2`` on a configuration
        error.
    """
    for stream in (sys.stdout, sys.stderr):
        # A function name or a recorded reason can hold a character the
        # console's encoding lacks; show it escaped instead of failing.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    options = _parser().parse_args(argv)
    commands = {"report": _report, "query": _query, "check": _check}
    try:
        return commands[options.command](options)
    except ConfigError as error:
        print(f"find_duplicates: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
