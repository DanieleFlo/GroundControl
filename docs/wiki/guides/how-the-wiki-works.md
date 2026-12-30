---
id: guide:how-the-wiki-works
category: guides
---

# How the wiki works

Where the parts of the wiki are and why they are built this way.

## What agents write and what the system writes

> Texts come from agents, everything else is derived

Agents give a page name, a chapter title and a text. `ChapterService` stores them in `.spec/wiki/`, one JSON file for each guide, and publishes the page at once.

Pages, order, line ranges, chapter lists, indexes and log are derived. Nobody edits them, so they cannot disagree with the text. The guides are outside the snapshot: a new chapter does not ask for a new verification.

| Module in `src/groundcontrol/services/` | Responsibility |
|---|---|
| `wiki_chapters.py` | Chapters written by agents |
| `wiki_sections.py` | Line ranges, gist and size of the chapters of a page |
| `wiki_index.py` | Indexes and check of the listed ranges |
| `wiki_query.py`, `wiki_reading.py` | Search and reading by chapter |
| `wiki.py` | Compile, ingest, lint and log |

## How line ranges stay correct

> Computed from the final file and checked by lint

`scan_sections` reads the finished text and ignores headings inside code blocks and frontmatter. A chapter starts at its heading and ends at the last line of text before the next heading of the same level.

A long page starts with its own chapter list. The list has one line for each chapter, so its length is known before it is written and all ranges move by that number. Theorem `THM090` proves that the ranges stay ordered and disjoint.

`spec wiki lint` compares every listed range with the file. The name of a chapter is safer than its lines after an edit: in a test the old range pointed to another chapter, the name still opened the right one.

## Why pages do not show the snapshot

> Small diffs and pages that are stale only when their text is

Only `docs/index.md` holds the snapshot of the last compile. When every page had it, changing one specification rewrote 183 files.

A page of a specification or a guide is stale when its text differs from a fresh one. The reports in `overviews/` also show runs and approvals, so they are stale only when the snapshot changed.

## How search chooses chapters

> Ranking, limits and measured results

`spec wiki query` ranks chapters with FTS5 in a separate database, `.spec/cache/chapters.db`, that rebuilds itself when a wiki file changes. A chapter gains rank when the search on specifications also finds its page.

It returns at most 5 chapters with a gist and a size, never their text: the agent decides what to open.

On 24 questions with a scripted reader, the answer was among the first three chapters 19 times, with about 800 tokens for each question. The search by page found 21 and used about 3,200 tokens. When a question fails, use other words or open the category index.
