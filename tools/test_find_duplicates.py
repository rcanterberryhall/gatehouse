"""Fixture test for find_duplicates.py.

Builds small source trees in temporary directories and checks what the tool
reads from them, how it scores them and what it reports. Stdlib-only, like
the tool on its lexical backend. Run with:

    python tools/test_find_duplicates.py
"""

from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import find_duplicates as fd  # noqa: E402

ALPHA = '''"""Widget parser module."""


def parse(raw, strict=True):
    """Parse one raw widget line into a record."""
    # secret comment text
    fields = [part.strip() for part in raw.split(",")]
    if strict and len(fields) != 3:
        raise ValueError("a widget line has three fields")
    return {"name": fields[0], "size": fields[1], "colour": fields[2]}


class Reader:
    """Reads widget files."""

    def read(self, path):
        """Read every widget line of a file."""
        records = []
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                records.append(parse(line))
        return records

    def name(self):
        """Return the reader's name."""
        return self._name


def bare(values, limit):
    total = 0
    for value in values:
        if value > limit:
            total += value - limit
    return total
'''


def write(root: Path, relative: str, text: str, encoding: str = "utf-8") -> Path:
    """Write one source file under ``root`` and return its path."""
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode(encoding))
    return path


class TreeCase(unittest.TestCase):
    """A test with a temporary directory at ``self.root``."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "src"
        self.root.mkdir()


class CollectTest(TreeCase):
    def by_name(self) -> dict[str, fd.Function]:
        return {function.name: function for function in fd.collect(self.root)}

    def test_collect_names_functions_and_methods(self) -> None:
        write(self.root, "alpha.py", ALPHA)
        found = self.by_name()
        self.assertEqual((found["alpha.parse"].line, found["alpha.parse"].end), (4, 10))
        self.assertEqual(found["alpha.Reader.read"].line, 16)
        self.assertEqual(found["alpha.parse"].tree, "src")
        self.assertEqual(
            found["alpha.parse"].where, f"{(self.root / 'alpha.py').as_posix()}:4"
        )

    def test_package_modules_are_named_by_their_path(self) -> None:
        write(self.root, "pkg/__init__.py", ALPHA)
        write(self.root, "pkg/deep/mod.py", ALPHA)
        found = self.by_name()
        self.assertIn("pkg.parse", found)
        self.assertIn("pkg.deep.mod.Reader.read", found)

    def test_body_excludes_docstring_and_comments(self) -> None:
        write(self.root, "alpha.py", ALPHA)
        parse = self.by_name()["alpha.parse"]
        self.assertEqual(parse.doc, "Parse one raw widget line into a record.")
        self.assertNotIn("Parse one raw", parse.body)
        self.assertNotIn("secret comment", parse.body)
        self.assertIn("raw.split", parse.body)

    def test_small_functions_are_skipped(self) -> None:
        write(self.root, "alpha.py", ALPHA)
        self.assertNotIn("alpha.Reader.name", self.by_name())

    def test_function_without_docstring_has_empty_doc(self) -> None:
        write(self.root, "alpha.py", ALPHA)
        self.assertEqual(self.by_name()["alpha.bare"].doc, "")

    def test_unparsable_file_is_skipped_with_a_warning(self) -> None:
        write(self.root, "alpha.py", ALPHA)
        write(self.root, "broken.py", "def broken(:\n    pass\n")
        write(self.root, "latin.py", '"""Café."""\n', encoding="latin-1")
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            found = self.by_name()
        self.assertIn("alpha.parse", found)
        self.assertIn("broken.py", errors.getvalue())
        self.assertIn("latin.py", errors.getvalue())

    def test_special_methods_are_skipped(self) -> None:
        write(self.root, "alpha.py", ALPHA.replace("def read(", "def __enter__("))
        self.assertNotIn("alpha.Reader.__enter__", self.by_name())

    def test_build_and_hidden_folders_are_not_walked(self) -> None:
        write(self.root, ".venv/lib/alpha.py", ALPHA)
        write(self.root, "build/alpha.py", ALPHA)
        self.assertEqual(self.by_name(), {})


class CountingBackend:
    """A backend that records how many texts it was asked to embed."""

    def __init__(self, name: str = "counting") -> None:
        self.name = name
        self.asked: list[str] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.asked.extend(texts)
        return [[float(len(text)), 1.0] for text in texts]


def score(first: str, second: str) -> float:
    """Lexical similarity of two texts."""
    return fd.similarity(fd.LexicalBackend().embed([first, second]))[0][1]


class LexicalTest(unittest.TestCase):
    def test_lexical_identical_text_scores_one(self) -> None:
        text = "Parse one raw widget line into a record."
        self.assertAlmostEqual(score(text, text), 1.0, places=6)

    def test_lexical_unrelated_text_scores_low(self) -> None:
        self.assertLess(
            score(
                "Parse one raw widget line into a record.",
                "Open the door and feed the cat.",
            ),
            0.3,
        )

    def test_lexical_ignores_identifier_case_and_splits_names(self) -> None:
        self.assertGreater(score("read_config_file", "readConfigFile"), 0.9)

    def test_lexical_vectors_are_the_same_on_every_run(self) -> None:
        vector = fd.LexicalBackend().embed(["widget"])[0]
        self.assertEqual(vector.index(1.0), fd._bucket("widget"))
        self.assertEqual(fd._bucket("widget"), 140)


class SimilarityTest(unittest.TestCase):
    def test_empty_text_gives_a_zero_vector_and_zero_similarity(self) -> None:
        vectors = fd.Cache(None).vectors(fd.LexicalBackend(), ["", "widget line"])
        self.assertEqual(set(vectors[0]), {0.0})
        self.assertEqual(len(vectors[0]), len(vectors[1]))
        matrix = fd.similarity(vectors)
        self.assertEqual(matrix[0][1], 0.0)
        self.assertEqual(matrix[0][0], 0.0)

    def test_no_vectors_give_an_empty_matrix(self) -> None:
        self.assertEqual(len(fd.similarity([])), 0)

    def test_plain_and_numpy_agree(self) -> None:
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy is not installed")
        vectors = fd.LexicalBackend().embed(
            ["widget line", "widget record", "feed the cat"]
        )
        plain = fd._similarity_plain(vectors)
        fast = fd.similarity(vectors)
        for row in range(3):
            for column in range(3):
                self.assertAlmostEqual(plain[row][column], fast[row][column], places=6)


class CacheTest(TreeCase):
    def test_cache_embeds_each_text_once(self) -> None:
        path = self.root / "cache.json"
        backend = CountingBackend()
        first = fd.Cache(path)
        first.vectors(backend, ["one", "two"])
        first.save()
        second = fd.Cache(path)
        self.assertEqual(
            second.vectors(backend, ["two", "three"]), [[3.0, 1.0], [5.0, 1.0]]
        )
        self.assertEqual(backend.asked, ["one", "two", "three"])

    def test_cache_keeps_backends_apart(self) -> None:
        cache = fd.Cache(None)
        first, second = CountingBackend("first"), CountingBackend("second")
        cache.vectors(first, ["one"])
        cache.vectors(second, ["one"])
        self.assertEqual((first.asked, second.asked), (["one"], ["one"]))

    def test_damaged_cache_file_is_ignored_with_a_warning(self) -> None:
        path = self.root / "cache.json"
        path.write_text("{not json", encoding="utf-8")
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            cache = fd.Cache(path)
        self.assertEqual(cache.vectors(CountingBackend(), ["one"]), [[3.0, 1.0]])
        self.assertIn("cache.json", errors.getvalue())


class ModelBackendTest(unittest.TestCase):
    def test_model_backend_without_dependency_raises_config_error(self) -> None:
        held = sys.modules.get("fastembed")
        sys.modules["fastembed"] = None  # type: ignore[assignment]
        try:
            with self.assertRaises(fd.ConfigError) as raised:
                fd.ModelBackend("x")
        finally:
            if held is None:
                del sys.modules["fastembed"]
            else:
                sys.modules["fastembed"] = held
        self.assertIn("pip install fastembed", str(raised.exception))


BETA = '''"""Second widget module."""


def split_line(text, strict=True):
    """Turn a raw widget line into a record."""
    fields = [part.strip() for part in text.split(",")]
    if strict and len(fields) != 3:
        raise ValueError("a widget line has three fields")
    return {"name": fields[0], "size": fields[1], "colour": fields[2]}


def feed(cats, bowls, amount):
    """Share food between the cats."""
    served = {}
    for cat, bowl in zip(cats, bowls):
        served[cat] = bowl.fill(amount / len(cats))
    return served


def tally(values, limit):
    total = 0
    for value in values:
        if value > limit:
            total += value - limit
    return total
'''


def run(*arguments: str) -> tuple[int, str, str]:
    """Run the command line; return its exit code, stdout and stderr."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = fd.main(list(arguments))
        except SystemExit as stop:
            code = int(stop.code or 0)
    return code, out.getvalue(), err.getvalue()


class MinimumsTest(unittest.TestCase):
    def test_minimums_follow_the_backend_and_model(self) -> None:
        self.assertEqual(fd.minimums("lexical", fd.CODE_MODEL), (0.80, 0.85))
        self.assertEqual(fd.minimums("model", fd.DEFAULT_MODEL), (0.90, 0.95))
        self.assertEqual(fd.minimums("model", fd.CODE_MODEL), (0.85, 0.90))
        self.assertEqual(fd.minimums("model", "some/other-model"), (0.90, 0.95))


class ReadingTest(unittest.TestCase):
    def test_reading_of_the_four_combinations(self) -> None:
        cases = {
            (0.9, 0.9): fd.COPY,
            (0.9, 0.2): fd.SAME_JOB,
            (0.2, 0.9): fd.SAME_SHAPE,
            (0.2, 0.2): None,
            (None, 0.9): fd.SAME_SHAPE,
            (None, 0.2): None,
        }
        for (doc, body), expected in cases.items():
            self.assertEqual(fd.reading(doc, body, 0.8, 0.8), expected, (doc, body))


class PairsTest(TreeCase):
    def setUp(self) -> None:
        super().setUp()
        write(self.root, "alpha.py", ALPHA)
        write(self.root, "beta.py", BETA)
        self.functions = fd.collect(self.root)

    def found(self, **options) -> list[fd.Pair]:
        return fd.pairs(
            self.functions, fd.LexicalBackend(), fd.Cache(None), 0.5, 0.8, **options
        )

    def test_pairs_finds_a_renamed_copy(self) -> None:
        first = self.found()[0]
        self.assertEqual(
            {first.a.name, first.b.name}, {"alpha.parse", "beta.split_line"}
        )
        self.assertEqual(first.reading, fd.COPY)

    def test_pairs_never_pairs_a_function_with_itself_or_twice(self) -> None:
        seen = [frozenset((pair.a.name, pair.b.name)) for pair in self.found()]
        self.assertTrue(all(len(names) == 2 for names in seen))
        self.assertEqual(len(seen), len(set(seen)))

    def test_pairs_focus_keeps_only_pairs_touching_a_function_under_review(
        self,
    ) -> None:
        self.assertEqual(self.found(focus={"src:beta.feed"}), [])
        kept = self.found(focus={"src:beta.tally"})
        self.assertEqual(len(kept), 1)
        self.assertEqual({kept[0].a.name, kept[0].b.name}, {"alpha.bare", "beta.tally"})

    def test_pairs_without_docstring_reports_no_doc_score(self) -> None:
        pair = self.found(focus={"src:beta.tally"})[0]
        self.assertIsNone(pair.doc)
        self.assertEqual(pair.reading, fd.SAME_SHAPE)
        row = fd.render([pair], 0.5, 0.8).splitlines()[-1]
        self.assertIn("| - |", row)

    def test_render_lists_location_scores_and_reading(self) -> None:
        found = self.found()
        text = fd.render(found, 0.5, 0.8, compared=len(self.functions))
        row = next(line for line in text.splitlines() if line.startswith("| 1 |"))
        self.assertIn(fd.COPY, row)
        self.assertIn(f"{found[0].doc:.2f}", row)
        self.assertIn(f"{found[0].body:.2f}", row)
        self.assertIn(f"{(self.root / 'alpha.py').as_posix()}:4", row)
        self.assertIn(f"{(self.root / 'beta.py').as_posix()}:4", row)
        order = [fd.COPY, fd.SAME_JOB, fd.SAME_SHAPE]
        ranks = [(order.index(pair.reading), -pair.rank) for pair in found]
        self.assertEqual(ranks, sorted(ranks))
        self.assertGreater(len({pair.reading for pair in found}), 1)
        self.assertIn(f"{len(self.functions)} functions compared", text)

    def test_a_wrapper_is_not_paired_with_what_it_calls(self) -> None:
        wrapper = (
            "def feed_all(cats, bowls, amount, log):\n"
            '    """Share food between the cats."""\n'
            "    log.info('feeding %d cats from %d bowls', len(cats), len(bowls))\n"
            "    return feed(cats, bowls, amount)\n"
        )
        write(self.root, "gamma.py", wrapper)
        found = fd.pairs(
            fd.collect(self.root), fd.LexicalBackend(), fd.Cache(None), 0.5, 0.8
        )
        names = [{pair.a.name, pair.b.name} for pair in found]
        self.assertNotIn({"beta.feed", "gamma.feed_all"}, names)
        self.assertIn("gamma.feed_all", {f.name for f in fd.collect(self.root)})

    def test_render_empty_says_no_pairs(self) -> None:
        self.assertIn("No pairs reported.", fd.render([], 0.8, 0.8))

    def test_query_returns_the_nearest_function_first(self) -> None:
        found = fd.nearest(
            "share food between cats",
            self.functions,
            fd.LexicalBackend(),
            fd.Cache(None),
            top=3,
        )
        self.assertEqual(found[0][0].name, "beta.feed")
        self.assertEqual(len(found), 3)


class CommandTest(TreeCase):
    def test_report_command_writes_the_file_and_exits_0(self) -> None:
        write(self.root, "alpha.py", ALPHA)
        write(self.root, "beta.py", BETA)
        out = self.root.parent / "report.md"
        code, printed, _ = run(
            "report",
            "--src-root",
            str(self.root),
            "--doc-min",
            "0.5",
            "--out",
            str(out),
        )
        self.assertEqual(code, 0)
        self.assertIn("alpha.parse", out.read_text(encoding="utf-8"))
        self.assertIn("pairs written", printed)

    def test_report_on_a_tree_with_nothing_to_compare_exits_0(self) -> None:
        write(self.root, "tiny.py", "def one():\n    return 1\n")
        code, printed, _ = run("report", "--src-root", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("No pairs reported.", printed)

    def test_also_trees_are_compared_and_labelled(self) -> None:
        shared = self.root.parent / "shared"
        write(self.root, "alpha.py", ALPHA)
        write(shared, "beta.py", BETA)
        write(shared, "gamma.py", BETA)
        code, printed, _ = run(
            "report",
            "--src-root",
            str(self.root),
            "--also",
            str(shared),
            "--doc-min",
            "0.5",
        )
        self.assertEqual(code, 0)
        self.assertIn("`alpha.parse` [src]", printed)
        self.assertIn("`beta.split_line` [shared]", printed)
        rows = [
            line
            for line in printed.splitlines()
            if line.startswith("| ") and "[" in line
        ]
        self.assertTrue(rows)
        self.assertTrue(
            all("[src]" in row for row in rows), "a pair within --also was reported"
        )

    def test_query_command_prints_the_nearest_first(self) -> None:
        write(self.root, "beta.py", BETA)
        code, printed, _ = run(
            "query", "--src-root", str(self.root), "share food between cats"
        )
        self.assertEqual(code, 0)
        self.assertIn("beta.feed", printed.splitlines()[0])
        self.assertIn("Share food between the cats.", printed.splitlines()[0])

    def test_missing_source_root_exits_2(self) -> None:
        code, _, errors = run("report", "--src-root", str(self.root / "absent"))
        self.assertEqual(code, 2)
        self.assertIn("--src-root", errors)

    def test_model_backend_missing_dependency_exits_2_without_traceback(self) -> None:
        write(self.root, "alpha.py", ALPHA)
        held = sys.modules.get("fastembed")
        sys.modules["fastembed"] = None  # type: ignore[assignment]
        try:
            code, _, errors = run(
                "report", "--src-root", str(self.root), "--backend", "model"
            )
        finally:
            if held is None:
                del sys.modules["fastembed"]
            else:
                sys.modules["fastembed"] = held
        self.assertEqual(code, 2)
        self.assertIn("pip install fastembed", errors)
        self.assertNotIn("Traceback", errors)


class ByteOrderMarkTest(TreeCase):
    def test_a_file_with_a_byte_order_mark_is_read(self) -> None:
        (self.root / "alpha.py").write_bytes(b"\xef\xbb\xbf" + ALPHA.encode("utf-8"))
        names = {function.name for function in fd.collect(self.root)}
        self.assertIn("alpha.parse", names)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class ChangedTest(TreeCase):
    def git(self, *arguments: str) -> None:
        subprocess.run(
            [
                "git",
                "-C",
                str(self.root),
                "-c",
                "user.name=t",
                "-c",
                "user.email=t@example.com",
            ]
            + list(arguments),
            check=True,
            capture_output=True,
        )

    def setUp(self) -> None:
        super().setUp()
        write(self.root, "alpha.py", ALPHA)
        write(self.root, "beta.py", BETA)
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        write(
            self.root,
            "beta.py",
            BETA.replace("total += value - limit", "total += value"),
        )
        self.git("commit", "-q", "-am", "second")

    def test_changed_names_from_a_git_range(self) -> None:
        names = fd.changed_names(self.root, "HEAD~1..HEAD", fd.collect(self.root))
        self.assertEqual(names, {"src:beta.tally"})

    def test_changed_survives_a_diff_that_is_not_utf8(self) -> None:
        (self.root / "legacy.txt").write_bytes(b"caf\xe9 \xff\xfe\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "third")
        names = fd.changed_names(self.root, "HEAD~2..HEAD", fd.collect(self.root))
        self.assertEqual(names, {"src:beta.tally"})

    def test_report_changed_lists_only_pairs_touching_the_change(self) -> None:
        code, printed, _ = run(
            "report",
            "--src-root",
            str(self.root),
            "--doc-min",
            "0.5",
            "--body-min",
            "0.7",
            "--changed",
            "HEAD~1..HEAD",
        )
        self.assertEqual(code, 0)
        rows = [
            line
            for line in printed.splitlines()
            if line.startswith("| ") and "`" in line
        ]
        self.assertTrue(rows)
        self.assertTrue(all("beta.tally" in row for row in rows))

    def test_bad_git_range_exits_2(self) -> None:
        code, _, errors = run(
            "report", "--src-root", str(self.root), "--changed", "no-such..ref"
        )
        self.assertEqual(code, 2)
        self.assertIn("git diff", errors)

    def test_changed_outside_a_repository_exits_2(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        outside = Path(folder.name) / "src"
        write(outside, "alpha.py", ALPHA)
        code, _, errors = run(
            "report", "--src-root", str(outside), "--changed", "HEAD~1..HEAD"
        )
        if code == 0:
            self.skipTest("the temporary directory is inside a git repository")
        self.assertEqual(code, 2)
        self.assertIn("git", errors)


BOX = '''"""A box."""


class Box:
    """A box with a stored record."""

    @property
    def width(self):
        """Width of the box in millimetres, read from the stored record."""
        record = self._record
        if record is None:
            raise ValueError("no record")
        return record["width"] * 25.4 if record["inch"] else record["width"]

    @width.setter
    def width(self, value):
        """Store the width of the box, given in millimetres."""
        record = self._record
        if record is None:
            raise ValueError("no record")
        record["width"] = value / 25.4 if record["inch"] else value
'''


class IdentityTest(TreeCase):
    def test_a_name_that_occurs_once_is_the_dotted_name(self) -> None:
        write(self.root, "alpha.py", ALPHA)
        self.assertIn("alpha.parse", fd.identities(fd.collect(self.root)))

    def test_a_getter_and_setter_are_numbered_in_line_order(self) -> None:
        write(self.root, "box.py", BOX)
        functions = fd.collect(self.root)
        self.assertEqual(fd.identities(functions), ["box.Box.width", "box.Box.width#2"])
        self.assertLess(functions[0].line, functions[1].line)

    def test_numbering_follows_line_order_whatever_the_order_given(self) -> None:
        write(self.root, "box.py", BOX)
        functions = list(reversed(fd.collect(self.root)))
        self.assertEqual(fd.identities(functions), ["box.Box.width#2", "box.Box.width"])

    def test_skipped_files_are_listed(self) -> None:
        write(self.root, "good.py", ALPHA)
        write(self.root, "bad.py", "def (\n")
        skipped: list[Path] = []
        with contextlib.redirect_stderr(io.StringIO()):
            fd.collect(self.root, skipped=skipped)
        self.assertEqual([path.name for path in skipped], ["bad.py"])

    def test_a_score_a_rounding_error_under_the_minimum_counts(self) -> None:
        self.assertEqual(fd.reading(0.8499999999, 0.2, 0.85, 0.85), fd.SAME_JOB)
        self.assertEqual(fd.reading(0.2, 0.8499999999, 0.85, 0.85), fd.SAME_SHAPE)
        self.assertIsNone(fd.reading(0.849, 0.849, 0.85, 0.85))


HEADER = "doc-min: 0.80\nbody-min: 0.85\nmin-tokens: 12\n\n"
GOOD = (
    "# Pairs.\n"
    + HEADER
    + "reported | b.load | a.load | Siblings: draft | release.\n"
    + "by-hand | c.find | d.lookup |\n"
)


class RecordedFileTest(TreeCase):
    def read_bytes(self, data: bytes) -> fd.Recorded:
        path = self.root.parent / fd.PAIRS_NAME
        path.write_bytes(data)
        return fd.read_recorded(path)

    def read(self, text: str) -> fd.Recorded:
        return self.read_bytes(text.encode("utf-8"))

    def refused(self, text: str, *expected: str) -> None:
        with self.assertRaises(fd.ConfigError) as caught:
            self.read(text)
        for part in expected:
            self.assertIn(part, str(caught.exception))

    def test_a_file_is_read(self) -> None:
        recorded = self.read(GOOD)
        self.assertEqual(
            (recorded.doc_min, recorded.body_min, recorded.min_tokens),
            (0.80, 0.85, 12),
        )
        self.assertEqual(
            recorded.entries[0],
            fd.Entry("reported", "a.load", "b.load", "Siblings: draft | release."),
        )
        self.assertEqual(
            recorded.entries[1], fd.Entry("by-hand", "c.find", "d.lookup", "")
        )
        self.assertEqual(recorded.preamble, ["# Pairs."])

    def test_a_byte_order_mark_and_crlf_read_the_same(self) -> None:
        data = b"\xef\xbb\xbf" + GOOD.replace("\n", "\r\n").encode("utf-8")
        self.assertEqual(self.read_bytes(data), self.read(GOOD))

    def test_entries_are_read_in_name_order_whatever_the_file_order(self) -> None:
        recorded = self.read(
            HEADER + "reported | c.f | d.f | x\nreported | b.f | a.f | y\n"
        )
        self.assertEqual([entry.first for entry in recorded.entries], ["a.f", "c.f"])

    def test_an_entry_without_its_last_bar_has_an_empty_reason(self) -> None:
        recorded = self.read(HEADER + "by-hand | c.find | d.lookup\n")
        self.assertEqual(recorded.entries[0].reason, "")

    def test_writing_sorts_and_round_trips(self) -> None:
        path = self.root.parent / fd.PAIRS_NAME
        recorded = fd.Recorded(
            doc_min=0.8,
            body_min=0.855,
            min_tokens=12,
            entries=[
                fd.Entry("by-hand", "c.find", "d.lookup", ""),
                fd.Entry("reported", "a.load", "b.load", "Siblings | both."),
            ],
            preamble=["# Pairs."],
        )
        fd.write_recorded(path, recorded)
        data = path.read_bytes()
        text = data.decode("utf-8")
        self.assertNotIn(b"\r", data)
        self.assertTrue(text.endswith("d.lookup |\n"))
        self.assertLess(text.index("a.load"), text.index("c.find"))
        self.assertIn("doc-min: 0.80\n", text)
        self.assertIn("body-min: 0.855\n", text)
        again = fd.read_recorded(path)
        self.assertEqual(again.entries, sorted(recorded.entries, key=lambda e: e.first))
        self.assertEqual(
            (again.doc_min, again.body_min, again.min_tokens, again.preamble),
            (0.8, 0.855, 12, ["# Pairs."]),
        )

    def test_a_missing_header_line_is_refused(self) -> None:
        self.refused("doc-min: 0.80\nbody-min: 0.85\n", "min-tokens")

    def test_a_header_line_given_twice_is_refused(self) -> None:
        self.refused(HEADER + "doc-min: 0.70\n", "line 5")

    def test_a_header_value_that_is_not_a_number_is_refused(self) -> None:
        self.refused("doc-min: high\nbody-min: 0.85\nmin-tokens: 12\n", "line 1")

    def test_a_minimum_outside_nought_to_one_is_refused(self) -> None:
        self.refused("doc-min: 1.5\nbody-min: 0.85\nmin-tokens: 12\n", "line 1")
        self.refused("doc-min: nan\nbody-min: 0.85\nmin-tokens: 12\n", "line 1")

    def test_a_token_minimum_under_one_is_refused(self) -> None:
        self.refused("doc-min: 0.8\nbody-min: 0.85\nmin-tokens: 0\n", "line 3")

    def test_an_entry_above_the_header_is_refused(self) -> None:
        self.refused("reported | a.f | b.f | x\n" + HEADER, "line 1")

    def test_an_unknown_kind_is_refused(self) -> None:
        self.refused(HEADER + "accepted | a.f | b.f | x\n", "line 5", "accepted")

    def test_an_entry_with_two_parts_is_refused(self) -> None:
        self.refused(HEADER + "reported | a.f\n", "line 5")

    def test_a_name_holding_a_space_is_refused(self) -> None:
        self.refused(HEADER + "reported | a f | b.f | x\n", "line 5")

    def test_an_entry_naming_one_function_twice_is_refused(self) -> None:
        self.refused(HEADER + "reported | a.f | a.f | x\n", "line 5")

    def test_a_comment_below_an_entry_is_refused(self) -> None:
        self.refused(HEADER + "reported | a.f | b.f | x\n# later\n", "line 6")

    def test_a_line_that_is_neither_is_refused(self) -> None:
        self.refused(HEADER + "nonsense\n", "line 5")

    def test_a_pair_given_twice_is_refused_naming_both_lines(self) -> None:
        self.refused(
            HEADER + "reported | a.f | b.f | x\nby-hand | b.f | a.f | y\n",
            "line 5",
            "line 6",
        )

    def test_bytes_that_are_not_utf8_are_refused(self) -> None:
        with self.assertRaises(fd.ConfigError):
            self.read_bytes(b"doc-min: 0.8\xff\n")

    def test_a_directory_is_refused(self) -> None:
        with self.assertRaises(fd.ConfigError):
            fd.read_recorded(self.root)


TALLY = '''"""Tally module."""


def tally(values, limit):
    """Add up what is over the limit."""
    total = 0
    for value in values:
        if value > limit:
            total += value - limit
    return total
'''

NEAR_TALLY = TALLY.replace(
    "total += value - limit", "total += value - limit - 1"
).replace("Add up what is over the limit.", "Add up what is over the limit, less one.")

FEED = '''"""Feed module."""


def feed(cats, bowls, amount):
    """Share food between the cats."""
    served = {}
    for cat, bowl in zip(cats, bowls):
        served[cat] = bowl.fill(amount / len(cats))
    return served


def groom(cats, brushes, minutes):
    """Brush every cat for its share of the time."""
    done = []
    for cat, brush in zip(cats, brushes):
        done.append(brush.stroke(cat, minutes // len(cats)))
    return sorted(done)
'''

PAIR = "reported | one.tally | two.tally | Two tallies kept apart on purpose.\n"


class CheckTest(TreeCase):
    """One reported pair: ``one.tally`` and its copy ``two.tally``."""

    def setUp(self) -> None:
        super().setUp()
        write(self.root, "one.py", TALLY)
        write(self.root, "two.py", TALLY)
        write(self.root, "other.py", FEED)
        self.file = self.root.parent / fd.PAIRS_NAME

    def check(self, *extra: str) -> tuple[int, str, str]:
        return run(
            "check", "--src-root", str(self.root), "--pairs", str(self.file), *extra
        )

    def record(self, text: str) -> None:
        self.file.write_bytes((HEADER + text).encode("utf-8"))

    def test_an_unrecorded_pair_fails(self) -> None:
        self.record("")
        code, printed, errors = self.check()
        self.assertEqual(code, 1)
        self.assertIn("one.tally", printed)
        self.assertIn("two.tally", printed)
        self.assertIn("reported | one.tally | two.tally |", printed)
        self.assertIn("1 unrecorded", printed)
        self.assertIn("failed", printed)
        self.assertNotIn("Traceback", errors)

    def test_a_recorded_pair_passes(self) -> None:
        self.record(PAIR)
        code, printed, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("0 unrecorded", printed)
        self.assertIn("passed", printed)

    def test_the_names_of_an_entry_may_be_in_either_order(self) -> None:
        self.record("reported | two.tally | one.tally | Kept apart.\n")
        self.assertEqual(self.check()[0], 0)

    def test_an_entry_without_a_reason_fails(self) -> None:
        self.record("reported | one.tally | two.tally |\n")
        code, printed, _ = self.check()
        self.assertEqual(code, 1)
        self.assertIn("1 without a reason", printed)

    def test_an_entry_for_a_function_that_is_gone_fails(self) -> None:
        self.record(PAIR + "reported | gone.f | one.tally | Was a sibling.\n")
        code, printed, _ = self.check()
        self.assertEqual(code, 1)
        self.assertIn("gone.f", printed)
        self.assertIn("1 naming nothing", printed)

    def test_a_numbered_name_that_does_not_exist_fails(self) -> None:
        self.record(PAIR + "by-hand | one.tally#2 | other.feed | Read alike.\n")
        code, printed, _ = self.check()
        self.assertEqual(code, 1)
        self.assertIn("one.tally#2", printed)

    def test_a_pair_no_longer_reported_is_noted(self) -> None:
        self.record(PAIR + "reported | other.feed | other.groom | Were alike once.\n")
        code, printed, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("1 no longer reported", printed)
        self.assertIn("other.groom", printed)

    def test_a_pair_added_by_hand_is_never_noted(self) -> None:
        self.record(PAIR + "by-hand | other.feed | other.groom | Read alike.\n")
        code, printed, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("0 no longer reported", printed)

    def test_a_skipped_file_is_a_configuration_error(self) -> None:
        self.record(PAIR)
        write(self.root, "bad.py", "def (\n")
        code, _, errors = self.check()
        self.assertEqual(code, 2)
        self.assertIn("bad.py", errors)
        self.assertIn("whole tree", errors)
        self.assertNotIn("Traceback", errors)

    def test_a_missing_file_is_a_configuration_error(self) -> None:
        code, _, errors = self.check()
        self.assertEqual(code, 2)
        self.assertIn("--add", errors)

    def test_a_malformed_file_is_a_configuration_error(self) -> None:
        self.file.write_bytes(b"nonsense\n")
        code, _, errors = self.check()
        self.assertEqual(code, 2)
        self.assertIn("line 1", errors)

    def test_the_files_thresholds_are_used(self) -> None:
        write(self.root, "two.py", NEAR_TALLY)
        self.record("")
        self.assertEqual(self.check()[0], 1)
        self.file.write_bytes(b"doc-min: 1.00\nbody-min: 1.00\nmin-tokens: 12\n")
        code, printed, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("0 unrecorded", printed)

    def test_the_files_token_minimum_is_used(self) -> None:
        self.file.write_bytes(b"doc-min: 0.80\nbody-min: 0.85\nmin-tokens: 500\n")
        self.assertEqual(self.check()[0], 0)

    def test_add_creates_the_file_and_fails(self) -> None:
        code, printed, _ = self.check("--add")
        self.assertEqual(code, 1)
        self.assertIn("1 added", printed)
        recorded = fd.read_recorded(self.file)
        self.assertEqual(
            (recorded.doc_min, recorded.body_min, recorded.min_tokens),
            (fd.DOC_MIN, fd.BODY_MIN, fd.MIN_TOKENS),
        )
        self.assertEqual(
            recorded.entries, [fd.Entry("reported", "one.tally", "two.tally", "")]
        )

    def test_add_then_a_reason_passes(self) -> None:
        self.check("--add")
        text = self.file.read_text(encoding="utf-8")
        self.file.write_bytes(
            text.replace("two.tally |", "two.tally | Kept apart.").encode("utf-8")
        )
        self.assertEqual(self.check()[0], 0)

    def test_add_keeps_what_is_recorded(self) -> None:
        self.file.write_bytes(
            (
                "# Our pairs.\n"
                + HEADER
                + "by-hand | other.feed | other.groom | Read alike.\n"
            ).encode("utf-8")
        )
        self.assertEqual(self.check("--add")[0], 1)
        recorded = fd.read_recorded(self.file)
        self.assertEqual(recorded.preamble, ["# Our pairs."])
        self.assertEqual(
            [entry.kind for entry in recorded.entries], ["reported", "by-hand"]
        )

    def test_add_with_nothing_to_add_leaves_the_file_alone(self) -> None:
        self.record(PAIR)
        before = self.file.read_bytes()
        code, printed, _ = self.check("--add")
        self.assertEqual(code, 0)
        self.assertIn("0 added", printed)
        self.assertEqual(self.file.read_bytes(), before)

    def test_a_getter_and_setter_are_recorded_by_number(self) -> None:
        write(self.root, "box.py", BOX)
        self.record(PAIR)
        code, printed, _ = self.check()
        self.assertEqual(code, 1)
        self.assertIn("reported | box.Box.width | box.Box.width#2 |", printed)
        self.record(PAIR + "reported | box.Box.width | box.Box.width#2 | A pair.\n")
        self.assertEqual(self.check()[0], 0)

    def test_the_default_file_is_in_the_working_directory(self) -> None:
        self.record(PAIR)
        with contextlib.chdir(self.root.parent):
            code, _, _ = run("check", "--src-root", str(self.root))
        self.assertEqual(code, 0)

    def test_a_name_the_file_cannot_hold_is_a_configuration_error(self) -> None:
        write(self.root, "my dir/mod.py", TALLY)
        for extra in ((), ("--add",)):
            self.file.unlink(missing_ok=True)
            if not extra:
                self.record(PAIR)
            before = self.file.read_bytes() if self.file.exists() else None
            code, _, errors = self.check(*extra)
            self.assertEqual(code, 2)
            self.assertIn("my dir", errors)
            self.assertIn("space", errors)
            after = self.file.read_bytes() if self.file.exists() else None
            self.assertEqual(after, before)

    def test_a_folder_named_like_a_source_file_is_not_a_skipped_file(self) -> None:
        (self.root / "odd.py").mkdir()
        self.record(PAIR)
        self.assertEqual(self.check()[0], 0)

    def test_text_the_console_cannot_show_is_escaped_not_a_traceback(self) -> None:
        self.record(PAIR + "reported | gone.f | one.tally | r\u2192\u4e2d\n")
        done = subprocess.run(
            [
                sys.executable,
                str(Path(fd.__file__)),
                "check",
                "--src-root",
                str(self.root),
                "--pairs",
                str(self.file),
            ],
            capture_output=True,
            env={**os.environ, "PYTHONIOENCODING": "ascii"},
            check=False,
        )
        self.assertEqual(done.returncode, 1)
        self.assertNotIn(b"Traceback", done.stderr)
        self.assertIn(b"1 naming nothing", done.stdout)
        self.assertIn(b"\\u2192", done.stdout)

    def test_check_writes_no_cache(self) -> None:
        self.record(PAIR)
        with contextlib.chdir(self.root.parent):
            self.assertEqual(self.check()[0], 0)
        self.assertEqual(list(self.root.parent.rglob(fd.CACHE_NAME)), [])

    def test_a_source_root_that_is_not_a_folder_is_a_configuration_error(self) -> None:
        self.record(PAIR)
        code, _, errors = run(
            "check", "--src-root", str(self.root / "none"), "--pairs", str(self.file)
        )
        self.assertEqual(code, 2)
        self.assertIn("--src-root", errors)


class ExamineTest(TreeCase):
    def test_an_entry_with_one_name_gone_is_listed_once(self) -> None:
        write(self.root, "other.py", FEED)
        functions = fd.collect(self.root)
        entry = fd.Entry("reported", "gone.f", "other.feed", "")
        recorded = fd.Recorded(0.8, 0.85, 12, [entry], [])
        verdict = fd.examine(functions, [], recorded)
        self.assertEqual(verdict.vanished, [entry])
        self.assertEqual(verdict.no_reason, [])
        self.assertEqual(verdict.no_longer_reported, [])
        self.assertTrue(verdict.failed)


if __name__ == "__main__":
    unittest.main()
