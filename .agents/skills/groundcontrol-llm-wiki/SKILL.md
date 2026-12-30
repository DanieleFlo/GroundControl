---
name: groundcontrol-llm-wiki
description: Working with GroundControl's Karpathy 3-Layer LLM Wiki (`docs/raw/`, `docs/wiki/`, `docs/index.md`, `docs/log.md`), choosing chapters by lines and size (`spec wiki query`, `spec wiki read`), writing chapters (`spec wiki write`), deterministic compilation (`spec wiki compile`), and health linting (`spec wiki lint`). Activate before reading large docs, when knowledge is worth keeping, or after modifying specs/code.
managed-by: groundcontrol
---

# LLM Wiki: find, read and write chapters

You choose and write texts. The system composes the files, computes line ranges, builds the indexes and writes the log.

## 1. Find and read only what you need

```bash
spec wiki query "how does approval freshness work?"          # At most 5 chapters: name, lines, tokens, gist
spec wiki read "wiki/entities/s001-orders.md#requirements"   # One chapter, by the name in `read`
spec wiki read S001 --level outline                          # Chapter list of a page
spec wiki read S001 --lines 16-28                            # Some lines
```

1. Read the gist and the tokens of each chapter, then open the one that answers the question.
2. A page over `--max-tokens` returns its chapter list instead of cut text. Open a chapter from there.
3. To browse, open `docs/index.md`. It links one chapter index per category in `docs/index/`. An entry such as
   `L16-28 ~128 tok Title — gist` also works with any tool that reads a line range.
4. Add `--hops 1` for the specifications related to the matching ones.
5. Prefer `page#chapter` over lines after an edit: names stay, lines move.

## 2. Write what the code cannot tell

Write a chapter for practices, reasons and discoveries that a later agent would have to find again. Requirements
belong in specifications, not here.

```bash
spec wiki write working-here "Run the tests in parallel" --subtitle "Commands and time" --about S019 --file text.md
spec wiki move working-here run-the-tests-in-parallel --after ''   # First chapter
spec wiki remove working-here run-the-tests-in-parallel
```

- Give a guide name, a chapter title and the text (`--file` or stdin). The same title replaces the chapter.
- `--subtitle` is optional and appears in the index. Without it the index shows the first sentence.
- `--about` names the specifications the text depends on. When one changes, the index shows `[review: S019 changed]`.
  Check the text and write the chapter again to clear the mark.
- One subject per chapter. Do not write line numbers, chapter lists or index entries.
- `wiki_unanswered_questions` in `spec bootstrap` lists questions without results: good subjects for a chapter.

## 3. Folders

- `docs/raw/`: immutable sources. **Never edit or delete them.** Add one with `spec wiki ingest`.
- `docs/wiki/`: generated pages. **Never edit them by hand.** `guides/` comes from `.spec/wiki/`, `summaries/` from
  ingested sources, the other folders from the specifications.
- `docs/index.md`, `docs/index/`, `docs/log.md`: written by the system.

## 4. Compile and lint

After changing specs, bindings, workflows, Lean 4 theorems, instructions or skills:

```bash
spec wiki compile   # Rewrites only the pages that changed, the indexes and AGENTS.md
spec wiki lint      # issues_count MUST be 0
```

Writing a chapter publishes it at once and needs no compile. Lint checks links, indexes, stale pages, summaries,
contradictions and every listed line range. To sync skills separately, use `spec skills list` and `spec skills sync`.
