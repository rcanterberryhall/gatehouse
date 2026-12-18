"""Fixture test for find_duplicates.py.

Builds small source trees in temporary directories and checks what the tool
reads from them, how it scores them and what it reports. Stdlib-only, like
the tool on its lexical backend. Run with:

    python tools/test_find_duplicates.py
"""

from __future__ import annotations

import contextlib
import io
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


if __name__ == "__main__":
    unittest.main()
