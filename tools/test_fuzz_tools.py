"""Fuzz test for the tools shipped here.

Both tools read Python source files they did not write, so each is an entry
point that reads outside input and is fuzz tested in CI (STANDARDS.md
TST-004). Every check feeds one payload, as the bytes of a file, to a tool
through its public entry point and requires that the tool either does its
job or refuses the file with its own error. A traceback is a failure.

Budget: 200 generated payloads per test, 5 seconds per payload. Every file
in ``tools/fuzz_corpus/`` is replayed through every check on every run.

When a run fails, Hypothesis prints the payload. Save those bytes as a new
file in ``tools/fuzz_corpus/`` under a name that describes them, and commit
it with the fix: a failing input is kept as a regression case (TST-005).

Needs Hypothesis, pinned in ``.github/workflows/ci.yml``. The tools
themselves stay stdlib-only. Run with:

    python tools/test_fuzz_tools.py
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

import find_duplicates as fd  # noqa: E402
import gen_code_map as gcm  # noqa: E402

CORPUS = Path(__file__).resolve().parent / "fuzz_corpus"

BUDGET = settings(max_examples=200, deadline=5000, database=None, print_blob=True)

SEED = b'''"""Widget parser module."""

LIMIT: int = 3
"""Fields in one widget line."""


def parse(raw, strict=True):
    """Parse one raw widget line into a record."""
    fields = [part.strip() for part in raw.split(",")]
    if strict and len(fields) != LIMIT:
        raise ValueError("a widget line has three fields")
    return {"name": fields[0], "size": fields[1], "colour": fields[2]}


class Reader:
    """Reads widget files."""

    def read(self, path):
        """Read every widget line of a file."""
        with open(path) as handle:
            return [parse(line) for line in handle if line.strip()]
'''


@st.composite
def _mutated(draw: st.DrawFn, seed: bytes = SEED) -> bytes:
    """Valid content with one slice cut out and stray bytes put in."""
    start = draw(st.integers(0, len(seed)))
    end = draw(st.integers(start, len(seed)))
    cut = seed[:start] + seed[end:]
    offset = draw(st.integers(0, len(cut)))
    return cut[:offset] + draw(st.binary(max_size=64)) + cut[offset:]


def payloads() -> st.SearchStrategy[bytes]:
    """File contents to feed a tool: raw bytes, text, and damaged source."""
    return st.one_of(
        st.binary(max_size=4096),
        st.text(max_size=4096).map(lambda text: text.encode("utf-8", "replace")),
        _mutated(),
    )


@contextlib.contextmanager
def _quiet():
    """Swallow what a tool prints, so a run shows only failures."""
    with (
        contextlib.redirect_stdout(io.StringIO()),
        contextlib.redirect_stderr(io.StringIO()),
    ):
        yield


def check_collect(payload: bytes) -> None:
    """The duplicate finder reads a tree holding the payload as a module."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "src"
        root.mkdir()
        (root / "mod.py").write_bytes(payload)
        with _quiet():
            found = fd.collect(root)
        assert isinstance(found, list)


def check_report(payload: bytes) -> None:
    """The duplicate finder's report command runs over the payload."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "src"
        root.mkdir()
        (root / "mod.py").write_bytes(payload)
        (root / "seed.py").write_bytes(SEED)
        cache = Path(folder) / "cache.json"
        with _quiet():
            code = fd.main(["report", "--src-root", str(root), "--cache", str(cache)])
        assert code == 0, code


def check_changed_names(payload: bytes) -> None:
    """The duplicate finder reads the payload as the diff git printed."""
    top = Path(__file__).resolve().parent
    diff = "+++ b/mod.py\n" + payload.decode("utf-8", "replace")
    function = fd.Function(
        name="mod.parse",
        path=top / "mod.py",
        line=1,
        end=40,
        doc="",
        body="",
        tree="src",
    )

    def git(folder: Path, *arguments: str) -> str:
        return str(top) if arguments[0] == "rev-parse" else diff

    held = fd._git
    fd._git = git
    try:
        with _quiet(), contextlib.suppress(fd.ConfigError):
            assert isinstance(fd.changed_names(top, "a..b", [function]), set)
    finally:
        fd._git = held


RECORDED = b"""# Pairs.
doc-min: 0.80
body-min: 0.85
min-tokens: 12

reported | a.load | b.load | Siblings: draft | release.
by-hand | c.find | d.lookup |
"""


def recorded_payloads() -> st.SearchStrategy[bytes]:
    """Contents for a recorded-pairs file: raw, text, and a damaged good one."""
    return st.one_of(payloads(), _mutated(RECORDED))


def check_recorded_file(payload: bytes) -> None:
    """The duplicate finder reads the payload as its recorded-pairs file.

    A file it accepts is written back and read again, and must come out the
    same: rewriting the file never changes what it records.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / fd.PAIRS_NAME
        path.write_bytes(payload)
        with contextlib.suppress(fd.ConfigError):
            recorded = fd.read_recorded(path)
            fd.write_recorded(path, recorded)
            assert fd.read_recorded(path) == recorded


def _package(root: Path) -> Path:
    """Build a one-subpackage project under ``root``; return the subpackage."""
    sub = root / "pkg" / "sub"
    sub.mkdir(parents=True)
    (root / "pkg" / "__init__.py").write_bytes(b'"""Pkg."""\n')
    (sub / "__init__.py").write_bytes(b'"""Sub."""\n')
    return sub


def _code_map(root: Path, *arguments: str) -> int:
    """Run the code-map generator over the project under ``root``."""
    with _quiet():
        return gcm.main(["--src-root", "pkg", *arguments], repo_root=root)


def _check_code_map_source(payload: bytes, name: str) -> None:
    """Run the generator with the payload as the source file ``name``."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (_package(root) / name).write_bytes(payload)
        code = _code_map(root, "--init")
        assert code in (0, 2), code


def check_code_map_module(payload: bytes) -> None:
    """The code-map generator meets the payload as a module of a package."""
    _check_code_map_source(payload, "mod.py")


def check_code_map_init(payload: bytes) -> None:
    """The code-map generator meets the payload as a package ``__init__.py``."""
    _check_code_map_source(payload, "__init__.py")


def check_code_map_readme(payload: bytes) -> None:
    """The code-map generator meets the payload as a package README."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        sub = _package(root)
        assert _code_map(root, "--init") == 0
        (sub / "README.md").write_bytes(payload)
        code = _code_map(root, "--check")
        assert code in (0, 1, 2), code


CHECKS: list[Callable[[bytes], None]] = [
    check_collect,
    check_report,
    check_changed_names,
    check_recorded_file,
    check_code_map_module,
    check_code_map_init,
    check_code_map_readme,
]


def corpus() -> list[Path]:
    """The regression inputs, in name order."""
    return sorted(path for path in CORPUS.iterdir() if path.is_file())


class FuzzFindDuplicates(unittest.TestCase):
    """Generated payloads through the duplicate finder."""

    @BUDGET
    @given(payloads())
    def test_collect_survives(self, payload: bytes) -> None:
        check_collect(payload)

    @BUDGET
    @given(payloads())
    def test_report_survives(self, payload: bytes) -> None:
        check_report(payload)

    @BUDGET
    @given(payloads())
    def test_changed_names_survives(self, payload: bytes) -> None:
        check_changed_names(payload)


class FuzzRecordedPairs(unittest.TestCase):
    """Generated payloads as the recorded-pairs file."""

    @BUDGET
    @given(recorded_payloads())
    def test_recorded_file_survives(self, payload: bytes) -> None:
        check_recorded_file(payload)


class FuzzCodeMap(unittest.TestCase):
    """Generated payloads through the code-map generator."""

    @BUDGET
    @given(payloads())
    def test_module_survives(self, payload: bytes) -> None:
        check_code_map_module(payload)

    @BUDGET
    @given(payloads())
    def test_init_survives(self, payload: bytes) -> None:
        check_code_map_init(payload)

    @BUDGET
    @given(payloads())
    def test_readme_survives(self, payload: bytes) -> None:
        check_code_map_readme(payload)


class Corpus(unittest.TestCase):
    """Every kept input through every check."""

    def test_corpus_is_present(self) -> None:
        self.assertGreaterEqual(len(corpus()), 11)

    def test_corpus_replays(self) -> None:
        for path in corpus():
            for check in CHECKS:
                with self.subTest(case=path.name, check=check.__name__):
                    check(path.read_bytes())


if __name__ == "__main__":
    unittest.main()
