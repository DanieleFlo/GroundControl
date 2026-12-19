---
id: S044
kind: spec
category: entities
scope: groundcontrol.todos
revision: 7
status: active
effective_policy: mutable
policy_source: S044
snapshot: 2ced834c1458
---

# S044 — Multimedia Todos, plan publication and agent retrieval

Turn ordered frontend observations into versioned plans and traceable completed work without advancing workflow gates.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `7`
- **Scope:** `groundcontrol.todos` | **Effective Policy:** `mutable` (from `S044`)

## Purpose

Turn ordered frontend observations into versioned plans and traceable completed work without advancing workflow gates.


## Requirements

### Requirement: R01 (`ubiquitous`)

Each Todo MUST have a unique ID, nonblank title, ordered text and media blocks and a revision. Planned and completed records MUST have a published plan covering problem, outcome, steps, acceptance and verification.

### Requirement: R02 (`event_driven`)

WHEN the user captures a page, the dashboard SHALL support annotation and automatic attachment, reordering and review from compact state lists.

### Requirement: R03 (`ubiquitous`)

The CLI and dashboard SHALL share validated transitions, optional task and spec links, plan-only retrieval with managed paths, and state-filtered hybrid search with lexical fallback and an agent skill.

### Requirement: R04 (`unwanted`)

IF a caller submits a stale revision or invalid link the service MUST reject the entire edit.

### Requirement: R05 (`event_driven`)

WHEN a user searches Todos, the dashboard SHALL separate clearing the query from resetting submitted filters and provide full-width notes, plan sections and linked work with selectable task and spec suggestions.

### Requirement: R06 (`event_driven`)

WHEN deletion is confirmed for an editable Todo at its current revision, the service MUST remove it from lookup, search and backlinks without reusing the ID or changing linked work.

### Requirement: R07 (`event_driven`)

WHEN annotating a captured or imported image, users SHALL be able to place text, erase pen marks at different sizes and extend any edge with a chosen background while preserving edits on reopen.

### Requirement: R08 (`event_driven`)

WHEN agents read or mutate a Todo, the CLI MUST return compact evidence by default with rendered media paths, ordered captions and numbered pins, omitting coordinates, layer data, upload logs and event history.

### Requirement: R09 (`event_driven`)

WHEN editing notes, the dashboard SHALL center creation actions below navigation, confirm removal of nonempty blocks and announce successful manual saves.

### Requirement: R10 (`event_driven`)

WHEN annotating images, users SHALL be able to crop or extend any edge reversibly, pan the image, move independent layers and edit formatted text on the canvas. Saving MUST preserve editable layers and export a flattened image.

### Requirement: R11 (`event_driven`)

WHEN annotating a screenshot, the editor SHALL show dimmed image content outside the frame and a size-accurate eraser cursor without exporting these aids, and SHALL focus new text and select existing text on edit.

### Requirement: R12 (`event_driven`)

WHEN dragging from empty space in Move layer mode, the editor SHALL preview a rectangle in any direction and select enclosed layers on release for joint movement and deletion with undo.

### Requirement: R13 (`event_driven`)

WHEN viewing a Todo, the dashboard SHALL emphasize its title, offer explicit back navigation and copying of the ID and title, omit the New badge, and show the revision with the local date and time of the last persisted change.

### Requirement: R14 (`event_driven`)

WHEN a reader toggles the centered chevron below a text-only note, only that field SHALL switch between its original height and four times that height without changing content or revision.

### Requirement: R15 (`event_driven`)

WHEN the screenshot editor opens, it SHALL use equal viewport insets on all sides and fit the workspace into the space available below the controls. The workspace SHALL have no separate panel surface and SHALL scroll when zoomed beyond the visible area.

## Scenarios

#### Scenario: Publish
- **GIVEN** a new Todo
- **WHEN** a valid plan is published
- **THEN** the Todo becomes planned and the agent can read just the plan

#### Scenario: Reopen
- **GIVEN** a completed Todo
- **WHEN** the user reopens it
- **THEN** the published plan is retained and linked workflows stay unchanged

#### Scenario: Cancel deletion
- **GIVEN** an editable Todo
- **WHEN** the user cancels the delete dialog
- **THEN** the Todo remains available with the same revision

#### Scenario: Edit after cropping
- **GIVEN** a saved cropped screenshot with a text layer
- **WHEN** the editor reopens and the user expands a cropped edge
- **THEN** the hidden pixels are available and the text remains movable

#### Scenario: Select a group without drawing on the image
- **GIVEN** Two boxes inside a cropped screenshot
- **WHEN** The user drags a rectangle around both and releases, then moves the selection
- **THEN** Both boxes move together and undo restores their positions
- **AND** The exported image contains neither the rectangle nor the cropped margins.

#### Scenario: Reference a Todo in chat
- **GIVEN** A Todo with a saved title
- **WHEN** The reader copies the reference
- **THEN** The clipboard contains the Todo ID and title and the revision stays unchanged
- **AND** If clipboard access fails, the same reference is available for manual copying.

#### Scenario: Expand a text note for writing
- **GIVEN** Two text notes and an image
- **WHEN** The user expands one note and collapses it again
- **THEN** The arrow reverses, the original height returns and the selection is preserved
- **AND** Media captions and the other note keep their original height.

#### Scenario: Use the available screenshot editing space
- **GIVEN** A square screenshot in the editor
- **WHEN** The user fits the image and changes the viewport size
- **THEN** The whole image fits the available workspace at its original aspect ratio
- **AND** Crop handles remain reachable at fit size and the canvas can scroll when zoomed.

## Code Bindings

- `B255` → `groundcontrol.cli.commands.todo.create` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B256` → `groundcontrol.cli.commands.todo.list_todos` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B257` → `groundcontrol.cli.commands.todo.search` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B258` → `groundcontrol.cli.commands.todo.show` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B259` → `groundcontrol.cli.commands.todo.write` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B260` → `groundcontrol.cli.commands.todo.attach` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B261` → `groundcontrol.cli.commands.todo.transition` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B262` → `groundcontrol.dashboard.pages.todos.register_todo_pages` in `src/groundcontrol/dashboard/pages/todos.py` (`resolved`)
- `B263` → `groundcontrol.ir.todos.Evidence` in `src/groundcontrol/ir/todos.py` (`resolved`)
- `B264` → `groundcontrol.ir.todos.TodoPlan` in `src/groundcontrol/ir/todos.py` (`resolved`)
- `B265` → `groundcontrol.ir.todos.TodoBlock` in `src/groundcontrol/ir/todos.py` (`resolved`)
- `B266` → `groundcontrol.ir.todos.TodoRecord` in `src/groundcontrol/ir/todos.py` (`resolved`)
- `B267` → `groundcontrol.retrieval.todos.find_todos` in `src/groundcontrol/retrieval/todos.py` (`resolved`)
- `B268` → `groundcontrol.services.todo_media.resolve_asset` in `src/groundcontrol/services/todo_media.py` (`resolved`)
- `B269` → `groundcontrol.services.todo_media.store_upload` in `src/groundcontrol/services/todo_media.py` (`resolved`)
- `B270` → `groundcontrol.services.todo_preview.previews` in `src/groundcontrol/services/todo_preview.py` (`resolved`)
- `B271` → `groundcontrol.services.todos.TodoService` in `src/groundcontrol/services/todos.py` (`resolved`)
- `B272` → `groundcontrol.storage.todos.TodoStore` in `src/groundcontrol/storage/todos.py` (`resolved`)
- `B273` → `TodoService.link_options` in `src/groundcontrol/services/todos.py` (`resolved`)
- `B274` → `TodoService.agent_view` in `src/groundcontrol/services/todos.py` (`resolved`)

## Backlinks (Referenced By)

- [THM044 — Only planned and completed Todos have a published plan](../concepts/thm044-only-planned-and-completed-todos-have-a-published-plan.md) (`formalizes`)
- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [THM045 — Deletion preserves stale and completed Todos](../concepts/thm045-deletion-preserves-stale-and-completed-todos.md) (`formalizes`)
- [THM046 — Agent evidence is independent of stroke samples](../concepts/thm046-agent-evidence-is-independent-of-stroke-samples.md) (`formalizes`)
- [THM047 — Marquee selection is independent of drag direction](../concepts/thm047-marquee-selection-is-independent-of-drag-direction.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
