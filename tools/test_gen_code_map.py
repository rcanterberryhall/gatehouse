"""Fixture test for gen_code_map.py — exercises init, check, drift, and errors.

Builds a small two-package project in a temporary directory and drives the
generator through its lifecycle: ``--init`` bootstraps, ``--check`` passes
clean, a docstring edit makes ``--check`` fail, regeneration restores clean
while preserving hand-written narrative text, and damaged input exits 2.

Stdlib-only, like the script under test. Run with:

    python tools/test_gen_code_map.py
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gen_code_map as gcm  # noqa: E402

ALPHA_PARSER = '''"""Widget parser module."""


def parse_widget(raw: str, strict: bool = True) -> dict:
    """Parse one raw widget line into a record."""
    return {}
'''

BETA_EMIT = '''"""Report emitter."""


def emit_report(records: list) -> str:
    """Render records to a markdown report."""
    return ""
'''


def build_fixture(root: Path) -> None:
    """Create the two-package fixture project under ``root``."""
    acme = root / "src" / "acme"
    (acme / "alpha").mkdir(parents=True)
    (acme / "beta").mkdir(parents=True)
    (acme / "__init__.py").write_text(
        '"""acme — fixture project."""\n', encoding="utf-8"
    )
    (acme / "alpha" / "__init__.py").write_text(
        '"""Alpha package — parses widgets into records."""\n', encoding="utf-8"
    )
    (acme / "alpha" / "parser.py").write_text(ALPHA_PARSER, encoding="utf-8")
    (acme / "beta" / "__init__.py").write_text(
        '"""Beta package — emits reports from parsed records."""\n', encoding="utf-8"
    )
    (acme / "beta" / "emit.py").write_text(BETA_EMIT, encoding="utf-8")


def run(args: list[str], root: Path) -> int:
    """Invoke the generator's main() with stderr captured."""
    with contextlib.redirect_stderr(io.StringIO()):
        return gcm.main(["--src-root", "src/acme", *args], repo_root=root)


class GenCodeMapTest(unittest.TestCase):
    """Lifecycle tests against a temporary fixture project."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        build_fixture(self.root)

    def test_init_bootstraps_readmes_and_code_map(self) -> None:
        """--init creates package READMEs and the code map with extracted content."""
        self.assertEqual(run(["--init"], self.root), 0)
        alpha = (self.root / "src/acme/alpha/README.md").read_text(encoding="utf-8")
        self.assertIn(gcm.PKG_BEGIN, alpha)
        self.assertIn("parse_widget(raw: str, strict: bool=True) -> dict", alpha)
        self.assertIn("Parse one raw widget line into a record.", alpha)
        code_map = (self.root / "docs/code_map.md").read_text(encoding="utf-8")
        self.assertIn("Alpha package — parses widgets into records.", code_map)
        self.assertIn("`acme.beta`", code_map)

    def test_check_clean_after_init(self) -> None:
        """--check exits 0 immediately after --init."""
        run(["--init"], self.root)
        self.assertEqual(run(["--check"], self.root), 0)

    def test_check_detects_docstring_drift(self) -> None:
        """--check exits 1 after a docstring changes without regeneration."""
        run(["--init"], self.root)
        parser = self.root / "src/acme/alpha/parser.py"
        parser.write_text(
            parser.read_text(encoding="utf-8").replace("one raw widget", "a widget"),
            encoding="utf-8",
        )
        self.assertEqual(run(["--check"], self.root), 1)

    def test_regenerate_restores_clean_and_preserves_narrative(self) -> None:
        """Regeneration clears drift; hand-written text outside markers survives."""
        run(["--init"], self.root)
        readme = self.root / "src/acme/alpha/README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8").replace(
                "_TODO_: one-sentence elevator pitch.", "Parses widgets. Hand-written."
            ),
            encoding="utf-8",
        )
        parser = self.root / "src/acme/alpha/parser.py"
        parser.write_text(
            parser.read_text(encoding="utf-8").replace("one raw widget", "a widget"),
            encoding="utf-8",
        )
        self.assertEqual(run([], self.root), 0)
        self.assertEqual(run(["--check"], self.root), 0)
        self.assertIn(
            "Parses widgets. Hand-written.", readme.read_text(encoding="utf-8")
        )

    def test_missing_readme_without_init_is_config_error(self) -> None:
        """A package without a README exits 2 unless --init is given."""
        self.assertEqual(run([], self.root), 2)

    def test_damaged_marker_is_config_error(self) -> None:
        """A README missing its END marker exits 2 rather than guessing."""
        run(["--init"], self.root)
        readme = self.root / "src/acme/alpha/README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8").replace(gcm.PKG_END, ""),
            encoding="utf-8",
        )
        self.assertEqual(run([], self.root), 2)

    def test_readme_that_is_not_utf8_exits_2_and_says_how_to_fix_it(self) -> None:
        """A README in another encoding exits 2 and asks for UTF-8."""
        run(["--init"], self.root)
        readme = self.root / "src/acme/alpha/README.md"
        readme.write_bytes(readme.read_bytes().replace(b"\xe2\x80\x94", b"\x97"))
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = gcm.main(["--src-root", "src/acme", "--check"], repo_root=self.root)
        self.assertEqual(code, 2)
        self.assertIn("re-save it as UTF-8", errors.getvalue())

    def test_readme_that_is_a_directory_exits_2(self) -> None:
        """A directory where a README belongs exits 2 rather than crashing."""
        (self.root / "src/acme/alpha/README.md").mkdir()
        self.assertEqual(run(["--init"], self.root), 2)

    def test_source_with_a_coding_declaration_is_read(self) -> None:
        """A module declaring latin-1 is decoded as it declares."""
        (self.root / "src/acme/alpha/latin.py").write_bytes(
            b'# -*- coding: latin-1 -*-\n"""Caf\xe9 module."""\n'
        )
        self.assertEqual(run(["--init"], self.root), 0)
        readme = (self.root / "src/acme/alpha/README.md").read_text(encoding="utf-8")
        self.assertIn("Caf\u00e9 module.", readme)

    def test_unparsable_module_exits_2(self) -> None:
        """A module that does not parse exits 2 and names the file."""
        (self.root / "src/acme/alpha/broken.py").write_text("def (\n", encoding="utf-8")
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = gcm.main(["--src-root", "src/acme", "--init"], repo_root=self.root)
        self.assertEqual(code, 2)
        self.assertIn("broken.py", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
