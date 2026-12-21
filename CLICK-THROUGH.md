# Testing a user interface by using it

The method behind the three user-interface requirements in
[`STANDARDS.md`](STANDARDS.md): a blind pass before a release and after any
plan that changes what a first-time user meets (UI-001), a click-through of
every control a plan adds or changes before that plan is closed (UI-002),
and a sweep of every control in the program before a release (UI-003).

The three rows are the requirements. This guide is how to meet them well. It
describes procedure only: any of the passes can be carried out by a person
or by an AI agent, and nothing here depends on a particular operating system
or toolkit.

## The three passes

| Pass | Who drives | Finds | Misses |
|---|---|---|---|
| **Blind pass** | A reviewer who knows the user's trade but has never seen the program and has not read its source, tests, plans or earlier reports | Dead ends, missing capabilities, wording nobody outside the team understands, how long a first task really takes | Controls the tasks never lead to |
| **Click-through of new controls** | A reviewer given the plan's list of what to see | Whether the plan's own features work on the built program | Everything outside the list; anything a knowledgeable driver steps around without noticing |
| **Full sweep** | An inventory of every pressable control, each one triggered and its effect checked | Controls that do nothing, refuse silently, or do something other than their label | Whether anyone can find or understand them |

Each catches what the others cannot. A reviewer who knows the program,
building a real document, can finish in a third of the time a blind reviewer
takes and report none of the blind reviewer's outright failures, because it
knows where to look. Running both on the same task and comparing the times
measures how much of the program can be learned from the screen.

## The blind pass

**Make the reviewer actually blind.**

- Tell it the user's trade and goals in the user's words, never the
  program's structure. It does not read the repository, the tests, the
  plans, or any earlier run's notes. If it needs instructions for driving a
  window, keep those in a separate folder that holds nothing else.
- It does not read Help first. A person clicks around and opens Help only
  when stuck on one thing, reads the part that bears on it, and does not
  memorise it. The report says when Help was opened, after how long, and
  whether it answered.
- Use a fresh reviewer for each run. One that has seen the program is no
  longer blind.
- Write the brief in the user's words. A brief written by the people who
  built the feature hands the reviewer their vocabulary, and with it the
  answers.

**Give real work, not a feature tour.** "Build these two chapters of this
real document" exposes a missing capability; "try the Parameters grid" does
not. State milestones — first item made, first printed page, a second
similar item — and record the time to each. The first run's times are the
baseline later designs are judged against.

**One reviewer per way of working.** If the program is meant to support
several approaches to the same job — building from an outline, from a
library of reusable parts, from an equipment list, by copying an earlier
project — run a blind reviewer for each.

**Record each goal on four steps**, as the blind-pass requirement asks
(UI-001):

| Result | Meaning |
|---|---|
| obvious | Done without hesitation |
| found | Done after looking around |
| hard | Done, but only with Help, guesswork or a long search |
| failed | Not done |

Record them in a fixed table so runs can be compared across releases:

| Goal | Result | Time to milestone | Help opened | Note |
|---|---|---|---|---|
| | | | | |

## The click-through of new controls

The plan lists what it added or changed; the reviewer presses each one on
the built program and sees the effect, before the plan is closed (UI-002).
The reviewer may know the program.

"No error" is not a result. For each control the record states what it did:
it worked, it refused with a correct reason, it did nothing, or it did
something else.

Check the built program, not the development tree run from source, where
the two can differ: packaging, bundled files and start-up behaviour are part
of what the user gets.

## The full sweep

**Inventory first.** Derive every control from the code — actions, buttons,
context menus, double-click handlers, shortcuts, every dialog — and
cross-check the list against the running program for each kind of
selection, so that controls built at run time are not missed. This is the
inventory the sweep requirement asks for (UI-003).

**For each control record** the state it needs, what it should do, and one
of:

- works
- refused with a correct reason
- refused silently, or no effect
- error
- does something else
- not reached

The effect is checked, not only the absence of an exception.

**Hand over what could not be judged.** Where the sweep is automated, list
what it could not judge, by area, for a reviewer to look at on screen.

## For every pass

**Test at the size the program is used at.** Check with the window
maximized unless told otherwise. A pass at the default size hides problems
the user has and invents ones the user never sees. The arrangement of panels
the user has dragged into place is theirs and is not a finding.

**Protect the user's machine.**

- Where an agent drives the program on a machine someone is using, drive it
  with input posted to the window and with window capture, not the real
  pointer or keyboard, unless the user gives up the screen for that run.
- Say in the report what that way of driving cannot do — modifier keys,
  tooltips, menu clicks on some toolkits — so that an item that was not
  driven is not reported as seen, or as broken. Ask the user to press those
  few things by hand.
- Start the program with its settings folder pointed at a scratch
  directory, on a copy of an example project. Afterwards, verify that the
  user's real settings file has the modified time it had before.
- Do not use the clipboard. Stop only processes the run started, by process
  id. Where several sessions share a screen, take a lock file before any
  work with real input.
- Material from a real project stays outside every repository.

**Report so the findings can be acted on.**

- Per item: seen, not as expected (and what was seen), or not driven (and
  why), with a screenshot name.
- Defects most serious first, each with steps a person can repeat.
- Separate *could not be done at all* (a missing capability) from *could be
  done but was not found* (discoverability) from *broken*. They lead to
  different work.
- Ask the reviewer one design question the team is undecided on, such as
  where it first looked for a command.

**Close the loop.** A defect found on screen that the test suite did not
catch is fixed with a test that fails for that cause, as every bug fix lands
with a test that reproduces it (TST-003). Where the suite's environment
cannot show the cause — fonts, window activation, focus — the fix records
the probe that did. Rebuild and look on screen again after every fix: a fix
that passes review and tests can open a new fault beside it. What the user
reports seeing outranks what a reviewer reports, and goes first in the next
round.

## Pitfalls that each cost a run

- **A brief in the builders' words.** The reviewer inherits their
  vocabulary and is no longer blind to it.
- **An offscreen test platform.** It can substitute fonts and deliver focus
  events differently from a real screen, so a test passes while asserting
  nothing about what the user sees. Probe with the real platform and send
  real events in tests.
- **First-start timings of a packaged program.** A one-file executable
  unpacks itself on start; the first start is not the time a user waits
  after that.
- **Scratch runs writing real settings.** Scripts and test runs that start
  the program write the user's settings unless every child process gets its
  own settings folder.
- **The same fixer and the same reviewer wording, round after round.** They
  converge on what the tests check. The on-screen pass is the independent
  read.
- **A text box measured in the wrong font.** A control sized by a test
  environment's font can be one line tall on the real screen whatever its
  text.
- **A window that re-reads its data when it regains focus.** Closing a
  dialog re-activates the window behind it; typed text that was not yet
  saved is discarded on a path no unit test drives.
