# tools

Reference implementations for the self-documenting-structure standards: a
docstring and a hand-written README on every package (`STANDARDS.md`
DOC-006), a code map derived from those docstrings rather than hand-edited
(DOC-007), and CI enforcement so it cannot drift from the code (DOC-008).
And for the duplicate-function standards: a comparison by meaning before a
plan closes (CODE-005) and a look-up before a new function is written
(CODE-006), and a check in CI that fails while a reported pair has no
recorded disposition (CODE-007).
And for the fuzz-testing standards: a fuzz test in CI for every entry point
that reads outside input (TST-004), with each failing input kept as a
regression case (TST-005).

## `gen_code_map.py` — Python (working, tested)

### Why it exists

STANDARDS.md DOC-007/008 require every project to keep an orientation
layer — per-package API maps and a top-level package index — that is
**derived from docstrings, never hand-edited, and enforced in CI** so it
cannot drift from the code. This script is that mechanism as one vendorable
file: docstrings are the single source of documentation truth; everything
this script writes is a projection of them.

It maintains:

- a **Public API** section in each subpackage's `README.md` (signatures +
  docstring summaries, inside marker-delimited blocks — the hand-written
  header above the markers is never touched);
- a top-level `docs/code_map.md` indexing every package and its role (the
  first line of its `__init__.py` docstring).

Zero dependencies beyond the standard library (`ast` does the parsing).
`test_gen_code_map.py` is its fixture test — also stdlib-only, run with
`python tools/test_gen_code_map.py` — and gatehouse's own CI runs it along
with a version-pinned ruff gate (practicing CODE-003).

### How it works

Two phases: it reads and renders everything in memory first, and touches no
file until that is complete.

1. **Discover.** List the immediate subdirectories of `--src-root` that
   contain an `__init__.py`, skipping `_`-prefixed names. Each is one
   package; each gets one README.
2. **Extract.** Statically parse every public module in each package with
   the stdlib `ast` module — the code is **never imported or executed**, so
   the script is safe to run on any tree and needs no project environment.
   From the parse tree it collects public symbols (functions, classes and
   their public members, annotated constants) with their signatures and
   docstrings. `__all__`, when present, overrides the leading-underscore
   rule and pulls in re-exports from private modules.
3. **Render.** Compute the complete desired content of every target file
   in memory: each package README with only its marker-delimited block
   replaced (all hand-written text preserved byte-for-byte), and
   `docs/code_map.md` with only its index table replaced.
4. **Compare, then act** — the only step that depends on the mode:
   - **default:** write each file whose current content differs from the
     rendered content; identical files are left untouched (idempotent — a
     second run is always a no-op).
   - **`--check`:** write nothing; print a unified diff of every file that
     differs and exit 1. Because check and write share the same rendered
     desired-state from step 3, a clean `--check` guarantees regeneration
     would change nothing — the two modes cannot disagree.
   - **`--init`:** additionally create any missing README or code map from
     the bootstrap template (`_TODO_` narrative header + filled API block).

Exit codes: `0` clean/regenerated, `1` drift detected by `--check`, `2`
configuration error (missing README without `--init`, or a damaged/missing
marker pair — the script refuses to guess where a block belongs) or a file
that cannot be used: a source file that does not decode, parse or render, a
README or code map that is not UTF-8, or a path that cannot be written. The
message names the file.

Source files are decoded as Python decodes them: UTF-8 unless the file
carries an encoding declaration. READMEs and the code map are read and
written as UTF-8 on every platform. A README written by an earlier version
on Windows is in the system encoding wherever it holds a non-ASCII character
and is refused until it is re-saved as UTF-8.

### Adopting it in a new project

1. Copy `gen_code_map.py` into your repo (conventionally `tools/` or
   `scripts/`).
2. Bootstrap: `python tools/gen_code_map.py --src-root src/<yourpkg> --init`
   — creates each package README with `_TODO_` placeholders for the
   narrative header and a filled-in Public API block, plus
   `docs/code_map.md`.
3. Fill in the `_TODO_`s by hand (purpose, key concepts, relations,
   pitfalls). This is the half only a human/designer knows.
4. Wire the enforcement — regenerate on pre-commit, check in CI so
   documentation drift fails the build (DOC-008):

   `.pre-commit-config.yaml`:

   ```yaml
   repos:
     - repo: local
       hooks:
         - id: gen-code-map
           name: regenerate code map
           entry: python tools/gen_code_map.py --src-root src/yourpkg
           language: system
           pass_filenames: false
   ```

   CI step (any runner):

   ```yaml
   - name: Code map up to date
     run: python tools/gen_code_map.py --src-root src/yourpkg --check
   ```

   `--check` exits 1 and prints a diff when any README or the code map
   would change — documentation drift fails the build.

### Conventions the script assumes

- Layout `src/<package>/<subpackage>/` — each subpackage has `__init__.py`
  with a one-line docstring (its role in the code map) and gets a README.
- Public = not underscore-prefixed, or listed in the package's `__all__`
  (when `__all__` is set it wins, including re-exports from private
  modules).
- Never edit between the `<!-- BEGIN/END: AUTO-GENERATED ... -->` markers;
  everything outside them is yours.

## `find_duplicates.py` — Python (working, tested)

### Why it exists

STANDARDS.md CODE-005 requires that, before a plan closes, the functions it
added or changed are compared with the existing ones for duplication by
meaning, and that every reported pair is merged or recorded as deliberate.
CODE-006 advises querying the existing functions by intended behaviour
before writing a new one. This script does both.

It finds what a copy-paste detector cannot: two functions that do the same
job under different names. It can because every public function already
carries a docstring saying what it is for (DOC-002), so the comparison has
plain language to work with as well as code.

### How it works

1. **Read.** Parse every `.py` file under `--src-root` (and any `--also`
   tree) with the stdlib `ast` module. The code is **never imported or
   executed**. Each function and method becomes a record: dotted name,
   file and line, docstring, and body. The body is re-rendered from the
   parse tree, which removes the docstring, comments and layout.
2. **Leave out what cannot be a finding.** Bodies under `--min-tokens`
   words (default 12: getters, one-line wrappers) and special methods such
   as `__init__`, whose docstrings and shapes resemble each other without
   being duplicates. A nested function belongs to its parent's body.
3. **Embed.** Turn each docstring and each body into a vector, separately,
   through one of two backends (below).
4. **Compare.** Cosine similarity of every docstring with every other, and
   every body with every other. A pair is kept when either score reaches
   its minimum, and read from the two together:

   | Docstrings | Bodies | Reported as |
   |---|---|---|
   | similar | similar | copy |
   | similar | different | same job, two ways |
   | different or missing | similar | same shape, different purpose |

   A pair whose docstrings alone are similar is dropped when one function
   calls something named like the other: a wrapper shares its docstring
   with what it wraps.
5. **Report.** Markdown: copies first, then the same job done two ways,
   then the same shape; highest score first within each.

Exit codes: `0` whenever the report or answer was produced, whatever it
lists — pairs are not failures; `2` on a configuration error (a missing
folder, a git range git rejects, the model backend without its dependency).

### The two backends

| | `--backend lexical` (default) | `--backend model` |
|---|---|---|
| Needs | the standard library | `pip install fastembed` (brings `numpy`) |
| Compares | shared words, after splitting identifiers | meaning, from a local embedding model |
| Finds | copies and near copies | also the same job in different words |
| First run | 20 s for 800 functions; a second with `numpy` installed | downloads the model, then seconds to minutes |
| Use for | CI, a first look, no-dependency environments | the close-out report and the query |

The model runs on the machine: its weights are downloaded once and nothing
from the source is sent anywhere, which is what CODE-005's "the project's
own machines" asks for. Vectors are cached in `.find_duplicates_cache.json`
under `--src-root`, keyed by a hash of each text, so only changed functions
are embedded again. Add that file to `.gitignore`.

Two models have built-in minimums, set from a trial on a project of about
800 functions:

| `--model` | Size | Minimums (docstring, body) | Notes |
|---|---|---|---|
| `BAAI/bge-small-en-v1.5` (default) | 67 MB | 0.90, 0.95 | Half a minute for 800 functions. Scores crowd toward the top, so more sibling functions are listed. |
| `jinaai/jina-embeddings-v2-base-code` | 640 MB | 0.85, 0.90 | Trained on code. About two minutes and 3 GB of memory for 800 functions; a shorter list for the same findings, and better across modules. |

The lexical backend's minimums are 0.80 and 0.85. Any other model
`fastembed` knows can be named; it starts from 0.90 and 0.95 and wants its
own values.

### Commands

```
python tools/find_duplicates.py report --src-root src/yourpkg \
    --backend model --changed main...HEAD --out duplicates.md
```

```markdown
# Duplicate-function report

212 functions compared; docstring minimum 0.90, body minimum 0.95; 3 pairs reported.

| # | Reading | Docstring | Body | First | Second |
|---|---|---|---|---|---|
| 1 | copy | 0.97 | 0.99 | `alpha.parser.parse_widget` src/acme/alpha/parser.py:12 | `beta.loader.read_widget` src/acme/beta/loader.py:40 |
| 2 | same job, two ways | 0.93 | 0.71 | `alpha.units.to_metric` src/acme/alpha/units.py:8 | `gamma.convert.metric_of` src/acme/gamma/convert.py:31 |
| 3 | same shape, different purpose | 0.62 | 0.96 | `beta.table.add_row` src/acme/beta/table.py:55 | `beta.table.remove_row` src/acme/beta/table.py:73 |
```

Pair 1 is merged. Pair 2 is a decision: which of the two survives. Pair 3
is recorded as deliberate — adding and removing a row are alike by
construction.

- `--changed RANGE` keeps only pairs touching a function the git range
  changed. This is the close-out form: the plan answers for its own
  functions.
- `--also DIR` (repeatable) adds another source tree, such as a shared
  library. Pairs lying wholly in the other trees are not reported; rows are
  labelled with the tree each function came from.
- `--doc-min`, `--body-min` override the minimums; `--min-tokens` the
  smallest body kept.

```
python tools/find_duplicates.py query --src-root src/yourpkg \
    --backend model "parse one widget line into a record"
```

```
0.88  alpha.parser.parse_widget  src/acme/alpha/parser.py:12  Parse one raw widget line into a record.
0.81  beta.loader.read_widget  src/acme/beta/loader.py:40  Read a widget from one line of text.
```

The query scores the text against each function's docstring and its body
and keeps the better. Use the model backend for it: a description rarely
shares words with the code it describes.

### The check for CI

```
python tools/find_duplicates.py check --src-root src/yourpkg
```

`check` fails a build while a reported pair has no recorded disposition
(`STANDARDS.md` CODE-007). It compares the whole tree on the lexical
backend, needs nothing installed, and writes no cache. It reads
`duplicate-pairs.txt` from the working directory, or the file `--pairs`
names:

```
# Duplicate-function pairs with a recorded disposition.
doc-min: 0.80
body-min: 0.85
min-tokens: 12

reported | pkg.a.load | pkg.b.load | Siblings: one reads the draft, one the release.
by-hand  | pkg.c.find | pkg.d.lookup | Same lookup; merged when the d package is retired.
```

- The three header lines are required, and `check` compares at those
  values. It takes no threshold options: changing a minimum is an edit to
  the file.
- An entry is `kind | name | name | reason`. `reported` is a pair the
  comparison reports; `by-hand` is one a person found that it does not.
- A name is the function's dotted name. Where a name occurs more than once
  in the tree (a property's getter and setter), the second onward are
  numbered in file and line order: `m.Box.width`, `m.Box.width#2`. `check`
  prints the line to add for each unrecorded pair, so the names need not be
  worked out by hand.
- The reason is free text and may not be empty.
- `#` starts a comment. Comments are allowed only above the first entry:
  `check --add` rewrites the file with its entries in name order, and a
  comment among them would have no place to go. A note about one pair
  belongs in that pair's reason. When the file is rewritten the comments are
  kept, in order, above the header lines; blank lines and column padding are
  not kept.

| What `check` finds | Exit |
|---|---|
| A reported pair with no entry | 1 |
| An entry with an empty reason | 1 |
| An entry naming a function that does not exist | 1 |
| A `reported` entry whose functions exist but are no longer reported | 0, listed as a note |
| Nothing | 0 |
| A source file that could not be parsed; a missing or malformed file; `--src-root` that is not a folder; a file or folder name holding a space or a bar | 2 |

An entry whose pair has dropped under a minimum is noted and left, so a
score that crosses the line by a hundredth fails no build in either
direction. An entry for a function that is gone names nothing and fails
until it is removed.

`check --add` writes each unrecorded pair into the file with an empty
reason, creating the file if there is none, and still exits 1 until the
reasons are written.

In CI:

```yaml
      - name: Duplicate-function check
        run: python tools/find_duplicates.py check --src-root src/yourpkg
```

Run it with an interpreter that can parse every file in the tree. A file
written in newer syntax than the interpreter knows is a configuration
error, exit 2, where `report` only warns and skips it.

What to expect of it:

- **Time.** With the standard library alone it takes about 18 seconds for
  800 functions and grows with the square of the count; with numpy
  installed, about a second.
- **Names follow the layout.** A function is named from its file's path
  under `--src-root`, so point `--src-root` at the same folder in CI as on
  a workstation. A function in an `__init__.py` directly under the root is
  named after the root folder itself.
- **Numbers can shift.** Where two functions share a dotted name, adding a
  third above them, or one of them growing past `min-tokens`, renumbers
  them. The old entry then names the wrong function or none; the check
  fails and prints the line to record.
- **Not every function is compared.** A function shorter than `min-tokens`
  words, a special method, a nested function, and a function defined under
  an `if` or a `try` are left out, as they are in `report`. "The whole
  tree" means every file, not every definition.

### Adopting it in a new project

1. Copy `find_duplicates.py` into your repo (conventionally `tools/` or
   `scripts/`). Install `fastembed` in the development environment, not as
   a runtime dependency.
2. Add `.find_duplicates_cache.json` to `.gitignore`.
3. Run `report` once over the whole tree and work through it as its own
   piece of work. Adjust `--doc-min` and `--body-min` until the list is
   one you would read: every known duplicate present, and short enough for
   one sitting.
4. From then on, at close-out, run `report --changed <base>...HEAD` and
   put each pair's disposition in the verification record (CODE-005).
5. Tell the AI assistant, in the project's instructions, to run `query`
   before writing a new function (CODE-006).
6. Run `check --add` once. Merge each pair it lists or write its reason in
   `duplicate-pairs.txt`, commit the file, and add the CI step (CODE-007).
   On a tree of several hundred functions expect a few dozen pairs.

### Limits

- **Similar is not equivalent.** The report lists candidates. Sibling
  operations (add and remove, undo and redo) are alike by construction and
  will appear; they are dismissed in a line each.
- **House style inflates docstring scores.** Docstrings written to one
  pattern resemble each other for the pattern's sake. Set the minimums from
  the project's own pairs, not from the defaults.
- **A missing docstring halves the evidence.** Such a function is compared
  by body only and its docstring score shows as `-`.
- **Python only.** The reading, embedding and reporting are
  language-neutral; the extraction is `ast`. Another language needs its own
  step 1, as the code map does (below).
- The wrapper rule matches by name, so two unrelated functions are also
  dropped when their docstrings alone are similar and one calls something
  with the other's name.

## `test_fuzz_tools.py` — Python (working, tested)

### Why it exists

Both tools above are given a source tree and read whatever files are in it.
Those files are outside input: a half-saved module, a file in another
encoding, generated code nested deeper than the parser allows. Every entry
point that reads outside input has a fuzz test that CI runs, and a crash
fails the build (`STANDARDS.md` TST-004). `test_fuzz_tools.py` is that test
for this repository, and a pattern to copy.

Its first run found a real fault: the code-map generator ended in a
traceback on any source file that did not parse. It now names the file and
exits 2. Committing the corpus then exposed a second: the duplicate finder's
`--changed` option failed on a diff holding bytes that are not UTF-8.

### How it works

- **Payloads.** One Hypothesis strategy produces file contents as bytes,
  three ways: arbitrary bytes, arbitrary text, and a valid module with one
  slice cut out and stray bytes put in. The third reaches past the parser's
  first check into the code that walks a nearly valid tree.
- **Checks.** One plain function per entry point. It writes the payload into
  a temporary source tree, calls the tool through its public entry point,
  and asserts the outcome is one the tool documents: `collect` returns a
  list; `find_duplicates report` returns 0; `changed_names` returns a set
  when given the payload as the diff git printed; `read_recorded` accepts
  or refuses the payload as a recorded-pairs file, and what it accepts
  reads the same after `write_recorded` rewrites it; `gen_code_map` returns 0 or 2
  with the payload as a module or a package `__init__.py`, and 0, 1 or 2
  with the payload as a package README. An exception escaping the tool fails
  the check.
- **Budget.** 200 generated payloads per test and 5 seconds per payload,
  under half a minute in all. A payload that returns after more than 5
  seconds is reported as a failure. One that never returns is not seen by
  Hypothesis, which measures a call only once it ends; the CI job's
  `timeout-minutes` cuts that run off and fails the build.
- **Corpus.** Every file in `fuzz_corpus/` is replayed through every check
  on every run, before anything is generated. The files end in `.bin`, not
  `.py`, so that linters and the tools themselves do not try to read them,
  and are marked `-text` in `.gitattributes` so their bytes are never
  rewritten (CTR-002).

### Adopting it in a new project

1. Add Hypothesis to the development dependencies, pinned to an exact
   version.
2. List the project's entry points: every function through which a file, a
   network payload, user-entered text or another program's output arrives.
3. Write one check per entry point, asserting the outcomes the entry point
   documents, and one `@given` test per check. Build the payload strategy
   from valid examples of the project's own input format as well as from
   raw bytes; raw bytes alone rarely get past the first validation.
4. Add the CI step, in a job with a time limit so that an input that hangs
   also fails the build (TST-004).
5. When a run fails, save the printed payload as a file in the corpus
   directory under a name that describes it, and commit it with the fix
   (TST-005).
6. Demonstrate it once: plant a fault at an entry point and see the build
   fail. Record that in the verification record.

## C++ — design sketch (theoretical, no tooling shipped)

The code-map mechanism transfers to C++ conceptually, but **no C++ generator is
provided here and none of this has been exercised** — treat this section as
a starting point, not a tool.

The mapping:

| Python mechanism | C++ equivalent |
|---|---|
| Package (`__init__.py` directory) | Source/include subdirectory (module) |
| Docstrings | Doxygen comments (`///`, `/** ... */`) |
| Package one-liner (`__init__` docstring) | `\file` + `\brief` block in the module's primary header |
| Public API boundary (no `_` prefix / `__all__`) | The **header files** — what's declared in `include/` IS the public API; skip `detail`/`internal` namespaces |
| `ast` (stdlib parser) | **No stdlib parser exists** — extract with libclang (Python bindings over the C API) or Doxygen XML output |

The extraction backend is the only hard part. Two viable routes:

1. **libclang** (`pip install clang==<major matching your libclang.so>`):
   parse each header, walk cursors for public declarations (free functions,
   classes/structs, public methods, enums, type aliases), read
   `cursor.brief_comment` / `raw_comment` for the doc text. Robust against
   real C++ (templates, overloads, macros), but adds a
   version-sensitive dependency — the bindings' major version must match
   the installed `libclang.so`.
2. **Doxygen XML**: run `doxygen` with `GENERATE_XML = YES`, transform the
   XML into the marker-block markdown. Heavier, but Doxygen is the
   de-facto C++ documentation standard and handles everything.

Everything *around* extraction — the marker-delimited blocks, the
hand-written narrative header, `--init` bootstrapping, `--check` drift
detection, pre-commit + CI enforcement — is language-agnostic and can be
lifted from `gen_code_map.py` unchanged.

Illustrative target output for a header like:

```cpp
/// \file
/// \brief Alpha module — parses widgets into records.

namespace acme::alpha {

/// Parse one raw widget line into a record.
/// \param raw    the input line
/// \param strict throw on malformed input when true
WidgetRecord parse_widget(std::string_view raw, bool strict = true);

}  // namespace acme::alpha
```

would be:

```markdown
### `acme/alpha/parser.hpp`
*Alpha module — parses widgets into records.*

- `WidgetRecord parse_widget(std::string_view raw, bool strict = true)` — Parse one raw widget line into a record.
```

## C# / .NET — design sketch (theoretical, no tooling shipped)

The best-positioned language for this mechanism — the toolchain half-builds
it for you. Untested here; treat as a starting point.

| Python mechanism | .NET equivalent |
|---|---|
| Package (`__init__.py` directory) | Project (`.csproj`) or namespace within a solution |
| Docstrings | XML doc comments (`/// <summary>...`) — parsed by the compiler itself |
| Package one-liner (`__init__` docstring) | The project's `<Description>` property, or the `<summary>` on the namespace's anchor type |
| Public API boundary (no `_` prefix / `__all__`) | The `public` keyword — explicit in the language |
| `ast` (stdlib parser) | **The build output**: `<GenerateDocumentationFile>true</GenerateDocumentationFile>` makes every build emit an XML inventory of all documented public members with full signatures. Roslyn (Microsoft.CodeAnalysis) is the full parser if you outgrow it. |

Two properties make .NET the easy case:

1. **No parsing needed.** The compiler-generated XML doc file already *is*
   the extracted API — a generator is a small transform of that XML into
   the marker-block markdown, run after build.
2. **Docstring enforcement is native.** Compiler warning **CS1591** fires
   on any undocumented public member; with `<TreatWarningsAsErrors>`, the
   equivalent of DOC-002 — a docstring on every public member — is enforced
   by compilation itself, with no custom check required.

Illustrative source:

```csharp
namespace Acme.Alpha;

/// <summary>Parse one raw widget line into a record.</summary>
/// <param name="raw">The input line.</param>
/// <param name="strict">Throw on malformed input when true.</param>
public WidgetRecord ParseWidget(string raw, bool strict = true) { ... }
```

target output:

```markdown
### `Acme.Alpha`

- `WidgetRecord ParseWidget(string raw, bool strict = true)` — Parse one raw widget line into a record.
```

## TypeScript — design sketch (theoretical, no tooling shipped)

Strong fit for TypeScript; plain JavaScript is the weak case (no types,
JSDoc optional and unverifiable — it works only as well as comment
discipline holds). Untested here; treat as a starting point.

| Python mechanism | TypeScript equivalent |
|---|---|
| Package (`__init__.py` directory) | Directory module with an `index.ts` barrel |
| Docstrings | TSDoc comments (`/** ... */`) |
| Package one-liner (`__init__` docstring) | `@packageDocumentation` comment block in `index.ts` |
| Public API boundary (no `_` prefix / `__all__`) | `export` — and the barrel's re-exports play exactly the role of `__all__` |
| `ast` (stdlib parser) | TypeScript compiler API (`ts.createProgram` + symbol walk) |
| `--check` drift detection | **api-extractor** (Microsoft) does this natively: it emits an API report file you commit, and CI fails when the exported API drifts from the report — DOC-008 as an off-the-shelf tool |

For **Angular/React** the unit shifts: the public API isn't a module of
functions but a **component's contract** — `@Input()`/`@Output()` pairs in
Angular, props in React, plus routes and injectable services. The map
becomes a component index rather than a function map; Compodoc (Angular)
and react-docgen (React) are the extractors. Same per-directory READMEs,
same marker blocks, different extraction backend.

Illustrative source:

```typescript
/**
 * Parse one raw widget line into a record.
 * @param raw - the input line
 * @param strict - throw on malformed input when true
 */
export function parseWidget(raw: string, strict = true): WidgetRecord { ... }
```

target output:

```markdown
### `acme/alpha`

- `parseWidget(raw: string, strict = true): WidgetRecord` — Parse one raw widget line into a record.
```
