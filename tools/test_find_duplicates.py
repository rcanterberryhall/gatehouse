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


if __name__ == "__main__":
    unittest.main()
