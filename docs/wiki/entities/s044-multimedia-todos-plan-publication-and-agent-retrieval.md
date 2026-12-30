---
id: S044
kind: spec
category: entities
scope: groundcontrol.todos
revision: 22
status: active
effective_policy: mutable
policy_source: S044
---

# S044 — Multimedia Todos, plan publication and agent retrieval

Turn ordered frontend observations into versioned plans and traceable completed work without advancing workflow gates.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `22`
- **Scope:** `groundcontrol.todos` | **Effective Policy:** `mutable` (from `S044`)


**Chapters**

- L83-85 ~247 tok Requirement: R01 (`ubiquitous`) — Each Todo MUST have a unique ID, nonblank title, ordered text and media blocks, a…
- L87-89 ~45 tok Requirement: R02 (`event_driven`) — WHEN the user captures a page, the dashboard SHALL support annotation and automatic…
- L91-93 ~59 tok Requirement: R03 (`ubiquitous`) — The CLI and dashboard SHALL share validated transitions, optional task and spec links…
- L95-97 ~32 tok Requirement: R04 (`unwanted`) — IF a caller submits a stale revision or invalid link the service MUST reject the entire…
- L99-101 ~62 tok Requirement: R05 (`event_driven`) — WHEN a user searches Todos, the dashboard SHALL separate clearing the query from…
- L103-105 ~55 tok Requirement: R06 (`event_driven`) — WHEN deletion is confirmed for an editable Todo at its current revision, the service MUST…
- L107-109 ~58 tok Requirement: R07 (`event_driven`) — WHEN annotating a captured or imported image, users SHALL be able to place text, erase…
- L111-113 ~62 tok Requirement: R08 (`event_driven`) — WHEN agents read or mutate a Todo, the CLI MUST return compact evidence by default with…
- L115-117 ~67 tok Requirement: R09 (`event_driven`) — WHEN editing notes, the dashboard SHALL center creation actions below navigation, confirm…
- L119-121 ~66 tok Requirement: R10 (`event_driven`) — WHEN annotating images, users SHALL be able to crop or extend any edge reversibly, pan…
- L123-125 ~63 tok Requirement: R11 (`event_driven`) — WHEN annotating a screenshot, the editor SHALL show dimmed image content outside the…
- L127-129 ~56 tok Requirement: R12 (`event_driven`) — WHEN dragging from empty space in Move layer mode, the editor SHALL preview a rectangle…
- L131-133 ~66 tok Requirement: R13 (`event_driven`) — WHEN viewing a Todo, the dashboard SHALL emphasize its title, offer explicit back…
- L135-137 ~130 tok Requirement: R14 (`event_driven`) — WHEN viewing a text-only note, the dashboard SHALL open it at a normally large default…
- L139-141 ~73 tok Requirement: R15 (`event_driven`) — WHEN the screenshot editor opens, it SHALL use equal viewport insets on all sides and fit…
- L143-145 ~85 tok Requirement: R16 (`event_driven`) — WHEN viewing editable Todo notes, the dashboard SHALL display a persistent graphical hint…
- L147-149 ~169 tok Requirement: R17 (`event_driven`) — WHEN inspecting or updating published Todo plans, the Service Layer and CLI SHALL compute…
- L151-153 ~222 tok Requirement: R18 (`event_driven`) — WHEN viewing a Todo plan or Overview /, the dashboard SHALL render color-coded task cards…
- L155-157 ~186 tok Requirement: R19 (`event_driven`) — WHEN all subtasks of a non-failed, non-cancelled task are checked, the service SHALL…
- L159-161 ~101 tok Requirement: R20 (`ubiquitous`) — Agents SHALL track non-trivial execution requests in Todos (Macro-Task -> Plan Tasks ->…
- L163-165 ~170 tok Requirement: R21 (`event_driven`) — WHEN viewing a Todo detail page (/todos/{id}), the navigation header SHALL render a…
- L167-169 ~133 tok Requirement: R22 (`event_driven`) — WHEN authoring notes or capturing/annotating media in a Todo, the composer SHALL…
- L171-173 ~90 tok Requirement: R23 (`ubiquitous`) — The /todos list rows and find_todos() projection SHALL display per-Todo task completion…
- L175-177 ~157 tok Requirement: R24 (`ubiquitous`) — Every v2 Todo PlanTask SHALL support an optional list of referenced specification IDs…
- L179-181 ~120 tok Requirement: R25 (`event_driven`) — WHEN a HITL approval request (APR-###) is approved via ApprovalService, TodoService SHALL…
- L183-185 ~68 tok Requirement: R26 (`event_driven`) — WHEN viewing an image block, the dashboard SHALL render its description as safe sanitized…
- L187-189 ~114 tok Requirement: R27 (`event_driven`) — WHEN an editable image has numbered pins, the dashboard SHALL offer one button per pin…
- L191-193 ~119 tok Requirement: R28 (`event_driven`) — WHEN a Todo is saved while a blocked PlanTask references an approval request that is…
- L195-197 ~224 tok Requirement: R29 (`ubiquitous`) — The /todos list SHALL let the user give each new Todo a personal priority (Normal or Low…
- L201-204 ~38 tok Scenario: Publish — GIVEN a new Todo
- L206-209 ~39 tok Scenario: Reopen — GIVEN a completed Todo
- L211-214 ~41 tok Scenario: Cancel deletion — GIVEN an editable Todo
- L216-219 ~57 tok Scenario: Edit after cropping — GIVEN a saved cropped screenshot with a text layer
- L221-225 ~88 tok Scenario: Select a group without drawing on the image — GIVEN Two boxes inside a cropped screenshot
- L227-231 ~74 tok Scenario: Reference a Todo in chat — GIVEN A Todo with a saved title
- L233-237 ~76 tok Scenario: Expand a text note for writing — GIVEN Two text notes and an image
- L239-243 ~86 tok Scenario: Use the available screenshot editing space — GIVEN A square screenshot in the editor
- L245-248 ~78 tok Scenario: Plan tasks and subtasks — GIVEN a new Todo
- L250-253 ~85 tok Scenario: Fast CLI status updates — GIVEN a planned Todo with tasks and subtasks
- L255-258 ~105 tok Scenario: Markdown toggle and default large note — GIVEN a Todo with a nonempty Markdown text note
- L260-263 ~76 tok Scenario: Drag and drop cue — GIVEN an editable Todo notes page
- L265-268 ~103 tok Scenario: Active plan box on Overview and Workflows — GIVEN a planned Todo with an in_progress task and checked subtasks
- L270-273 ~115 tok Scenario: Circular progress rings and batch CLI updates — GIVEN a planned Todo with multiple tasks and subtasks
- L275-279 ~115 tok Scenario: Automatic task and Todo completion — GIVEN a planned Todo whose last remaining non-cancelled task has unchecked subtasks on a…
- L281-285 ~95 tok Scenario: Automatic failed state and recovery — GIVEN a planned Todo with active or pending tasks
- L287-291 ~133 tok Scenario: Overview grouped Todos feed and Show New toggle — GIVEN new, planned, failed, and completed Todos
- L293-297 ~120 tok Scenario: Verified spec run gate blocks premature Todo completion — GIVEN a planned Todo whose non-cancelled tasks are all done on an unverified snapshot
- L299-303 ~127 tok Scenario: Blocked approval link and cancelled task exclusion — GIVEN a planned Todo with a valid workflow_id per task
- L305-309 ~159 tok Scenario: Human Notes to Agent Plan flow and smart prompt copy — GIVEN A Todo in /todos/{id} transitioning from unplanned to planned and then having its…
- L311-315 ~182 tok Scenario: Unified composer, LIVE capture frame, distinct Highlight icon, and Todo list metadata — GIVEN An editable Todo with notes, live tab sharing, and multiple Todos on /todos and /
- L317-321 ~167 tok Scenario: PlanTask spec_ids validation, clickable spec chips, and E504 traceability — GIVEN a Todo v2 plan whose tasks declare spec_ids referencing existing repository…
- L323-327 ~144 tok Scenario: Auto-unblock blocked PlanTask on HITL approval — GIVEN An open Todo has a PlanTask in blocked status referencing APR-075 and another…
- L329-334 ~105 tok Scenario: Reference a pin from an image description — GIVEN Two images that both contain pin 1
- L336-339 ~68 tok Scenario: Task blocked after its approval was given — GIVEN APR-001 is already approved
- L341-345 ~85 tok Scenario: Lower the priority of a new Todo — GIVEN two new Todos on /todos
- L347-351 ~76 tok Scenario: Hide low priority Todos — GIVEN Normal and Low new Todos and a planned Todo
- L353-357 ~67 tok Scenario: Plan a Todo that has a priority — GIVEN a new Todo with Low priority
- L359-363 ~70 tok Scenario: Reveal the priority select — GIVEN a list of new Todos and a mouse

## Requirements

### Requirement: R01 (`ubiquitous`)

Each Todo MUST have a unique ID, nonblank title, ordered text and media blocks, a revision, and a state in (new, planned, failed, completed). Planned, failed, and completed records MUST have a published plan (macro-task) covering problem, outcome, and ordered tasks with unique IDs, a planning-time `workflow_id` (validated against configured Agent Workflows on new publications, backwards-compatible on persisted plans), statuses (pending, in_progress, blocked, done, failed, cancelled), optional `approval_id` (`APR-###`) on blocked tasks, unique per-task acceptance criteria, verification checks, and notes, and binary check/uncheck subtasks with composite <task-id>-<subtask-id> IDs. A PlanTask MUST NOT be done while any of its subtasks is unchecked; a completed Todo MUST have at least one non-cancelled task and all non-cancelled tasks done; a Todo with any failed task MUST be in state failed. Legacy v1 steps-based plans MUST remain readable.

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

WHEN editing notes, the dashboard SHALL center creation actions below navigation, confirm removal of nonempty blocks, auto-save edits without a manual Save now button, and announce persistence status, revision, and local timestamp.

### Requirement: R10 (`event_driven`)

WHEN annotating images, users SHALL be able to crop or extend any edge reversibly, pan the image, move independent layers and edit formatted text on the canvas. Saving MUST preserve editable layers and export a flattened image.

### Requirement: R11 (`event_driven`)

WHEN annotating a screenshot, the editor SHALL show dimmed image content outside the frame and a size-accurate eraser cursor without exporting these aids, and SHALL focus new text and select existing text on edit.

### Requirement: R12 (`event_driven`)

WHEN dragging from empty space in Move layer mode, the editor SHALL preview a rectangle in any direction and select enclosed layers on release for joint movement and deletion with undo.

### Requirement: R13 (`event_driven`)

WHEN viewing a Todo, the dashboard SHALL emphasize its title, offer explicit back navigation and copying of the ID and title, omit the New badge, and show the revision with the local date and time of the last persisted change.

### Requirement: R14 (`event_driven`)

WHEN viewing a text-only note, the dashboard SHALL open it at a normally large default height with safe sanitized Markdown rendered by default (opening newly created empty notes in raw edit mode), provide a top-right icon-only button whose icon and accessible label switch by mode between raw Markdown editing and parsed rendering, and retain the centered bottom chevron toggle to shrink to compact height and restore large height independently without changing content or revision.

### Requirement: R15 (`event_driven`)

WHEN the screenshot editor opens, it SHALL use equal viewport insets on all sides and fit the workspace into the space available below the controls. The workspace SHALL have no separate panel surface and SHALL scroll when zoomed beyond the visible area.

### Requirement: R16 (`event_driven`)

WHEN viewing editable Todo notes, the dashboard SHALL display a persistent graphical hint that images and files can be dragged onto the page and show a distinct drag-over highlight while files are dragged over the page, suppressing drop cues when read-only, completed, or when the image editor is open.

### Requirement: R17 (`event_driven`)

WHEN inspecting or updating published Todo plans, the Service Layer and CLI SHALL compute deterministic per-task completion percentages from subtasks and global plan completion percentages (excluding `cancelled` tasks from active denominators), and SHALL expose revision-checked fast CLI commands (spec todo plan tasks with optional --status and --task filters and deduplicated progress summary, spec todo plan next, batch spec todo plan task-status with --check-subtasks, --append-note, and --approval APR-###, and batch spec todo plan subtask returning compact mutation payloads) plus updated schema and synced agent skill documentation.

### Requirement: R18 (`event_driven`)

WHEN viewing a Todo plan or Overview `/`, the dashboard SHALL render color-coded task cards (pending, in_progress, blocked with clickable `/approvals/APR-###` link, done, failed, cancelled) with `workflow_id` chips, per-task subtasks, acceptance, verification, notes, `completion_blocked` banners, and live circular progress rings on /todos/{id}, and SHALL display the grouped `Todos` infinite-scroll feed on Overview `/` with active (planned/failed/blocked) Todos above a horizontal divider, completed Todos below (showing only the `COMPLETED` badge without a circular progress ring), an unchecked-by-default `Show New` checkbox at top-right that prepends `new` Todos above a top horizontal divider, concise essential rows with circular progress rings for non-completed planned/failed Todos, and live refresh without altering the semantic snapshot.

### Requirement: R19 (`event_driven`)

WHEN all subtasks of a non-failed, non-cancelled task are checked, the service SHALL automatically mark the task done and clear any `approval_id` (and reverting a subtask to unchecked SHALL move a done task back to in_progress); WHEN any task is failed, the Todo SHALL automatically transition to failed (remaining editable and deletable); WHEN all non-cancelled plan tasks become done (at least one) with no failed tasks, the Todo SHALL automatically transition to completed with completed_at set IF AND ONLY IF the current workspace snapshot is verified by `spec run` (`is_verified == true`), otherwise remaining `planned` with explicit `completion_blocked` feedback while manual complete MUST be rejected.

### Requirement: R20 (`ubiquitous`)

Agents SHALL track non-trivial execution requests in Todos (Macro-Task -> Plan Tasks -> Subtasks) using the Todo CLI and Service Layer (`overview_feed`, `todo_feed`) while Agent Workflows serve as reusable process blueprints and stage gates (`spec workflow list`, `spec workflow show`); historical `TSK-###` workflow tasks, routes, and backlinks SHALL remain readable.

### Requirement: R21 (`event_driven`)

WHEN viewing a Todo detail page (`/todos/{id}`), the navigation header SHALL render a directional `Human Notes` -> `Agent Plan` workflow bar (moving `Activity` and `Linked work` into dedicated boxes inside `Agent Plan`) and a single context-aware Agent Prompt copy button adjacent to `Agent Plan` with one distinct coherent icon per state and three configurable prompt states (`create` when no plan exists, `implement` when a plan is ready with unchanged notes, and `modify` ending in `:` when notes changed after publication / `review_changes` is true or the Todo is completed) backed by `/settings` templates and manual clipboard fallback.

### Requirement: R22 (`event_driven`)

WHEN authoring notes or capturing/annotating media in a Todo, the composer SHALL integrate the drag-and-drop / click-to-browse button directly beneath `Add text` and `Share tab` (omitting the redundant paperclip upload button), the active tab-sharing preview SHALL frame the video with a crisp red border and flush top-left `LIVE` badge (WCAG 2.1 AA in Light and Dark themes), and the screenshot annotator SHALL render a distinct chisel-tip highlighter SVG icon clearly differentiated from `Pen`.

### Requirement: R23 (`ubiquitous`)

The `/todos` list rows and `find_todos()` projection SHALL display per-Todo task completion counts and percentages adjacent to the title alongside right-aligned creation and last-modified timestamps, and `_overview_entry()` SHALL expose `created_at` and `completed_at` so Overview Todos rows display state-appropriate dates.

### Requirement: R24 (`ubiquitous`)

Every v2 Todo PlanTask SHALL support an optional list of referenced specification IDs (spec_ids) validated against existing repository specification nodes on plan publication, exposed in Todo plan CLI commands and JSON schema (spec schema --kind todo-plan), rendered as clickable /specs/{id} chips with inline editing on /todos/{id}#plan, and consumed by the E504 backward-chaining traceability gate; PlanTask workflow chips SHALL navigate directly to /workflows/{workflow_id}, and opening /todos/{id} for planned, completed, or failed Todos without a block anchor SHALL default to Agent Plan.

### Requirement: R25 (`event_driven`)

WHEN a HITL approval request (APR-###) is approved via ApprovalService, TodoService SHALL automatically unblock every blocked PlanTask across open (planned or failed) Todos whose approval_id matches APR-### by transitioning task status to in_progress, clearing approval_id, and recording an activity entry without mutating the semantic workspace snapshot, while leaving rejected/changes-requested tickets and unrelated approval_ids untouched.

### Requirement: R26 (`event_driven`)

WHEN viewing an image block, the dashboard SHALL render its description as safe sanitized Markdown with the same raw and rendered switch as text notes, and SHALL use a plain-text form of the description as the image alternative text.

### Requirement: R27 (`event_driven`)

WHEN an editable image has numbered pins, the dashboard SHALL offer one button per pin that inserts a Markdown reference unique to that image and pin at the cursor, or at the end of the description when no cursor was placed; activating a rendered reference SHALL reveal the image and highlight the pin, a reference to an absent pin SHALL be shown as missing, and the CLI SHALL return the same reference with each pin.

### Requirement: R28 (`event_driven`)

WHEN a Todo is saved while a blocked PlanTask references an approval request that is already approved, the service SHALL store that task as in_progress with approval_id cleared in the same revision and record an auto_unblock activity entry, so that the result does not depend on whether the task was blocked before or after the approval; a task whose request is unknown, pending, stale, rejected, or changes-requested SHALL stay blocked.

### Requirement: R29 (`ubiquitous`)

The `/todos` list SHALL let the user give each `new` Todo a personal priority (Normal or Low; Normal when none was chosen) with a select at the right of its row that fades in while the row is hovered or has keyboard focus and is always visible on devices without hover, SHALL group Low Todos after the other `new` Todos without any setting, and SHALL offer a page-level filter by priority that is kept in the URL. The priority SHALL apply only while a Todo is `new`: Todos in other states MUST show no priority control and MUST NOT be reordered among themselves or hidden by the priority filter, and setting a priority on them MUST be rejected. The priority is private to the user: it MUST NOT appear in CLI output, JSON schemas, or unified search, and setting it MUST NOT change the Todo revision, timestamps, activity, or the order of Todos returned to agents.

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

#### Scenario: Plan tasks and subtasks
- **GIVEN** a new Todo
- **WHEN** a v2 plan with tasks, per-task acceptance/verification/notes, and composite-ID subtasks is published
- **THEN** the plan stores isolated per-task metadata, rejects invalid composite subtask IDs, and migrates legacy v1 steps plans losslessly

#### Scenario: Fast CLI status updates
- **GIVEN** a planned Todo with tasks and subtasks
- **WHEN** an agent runs spec todo plan tasks, task-status, and subtask with the current revision
- **THEN** statuses and subtask checkmarks update atomically with recalculated per-task and global progress percentages while stale revisions are rejected

#### Scenario: Markdown toggle and default large note
- **GIVEN** a Todo with a nonempty Markdown text note
- **WHEN** the user opens the note and clicks the top-right icon-only toggle or the bottom chevron
- **THEN** parsed sanitized Markdown renders by default at a large height, the icon toggles between raw Markdown and parsed rendering, and the chevron shrinks and restores height without altering content or revision

#### Scenario: Drag and drop cue
- **GIVEN** an editable Todo notes page
- **WHEN** a user drags an image file over the page and drops it
- **THEN** a persistent hint and active drag-over highlight guide the drop and the image is appended without showing cues in read-only, completed, or editor-open states

#### Scenario: Active plan box on Overview and Workflows
- **GIVEN** a planned Todo with an in_progress task and checked subtasks
- **WHEN** the user views / and /workflows or updates a subtask via CLI
- **THEN** Overview `/` displays active Todos with circular progress rings above completed Todos, updates live without changing the semantic snapshot, and keeps `/workflows` focused on Agent Workflow blueprints

#### Scenario: Circular progress rings and batch CLI updates
- **GIVEN** a planned Todo with multiple tasks and subtasks
- **WHEN** an agent inspects spec todo plan next and runs batch task-status (--check-subtasks, --append-note) or batch subtask updates
- **THEN** compact deduplicated JSON responses return updated progress atomically, and /todos/{id}#plan and / render accessible circular progress rings with centered completion percentages for active items

#### Scenario: Automatic task and Todo completion
- **GIVEN** a planned Todo whose last remaining non-cancelled task has unchecked subtasks on a verified snapshot
- **WHEN** the last unchecked subtask is checked
- **THEN** the task automatically becomes done and the Todo automatically transitions to completed with completed_at set
- **AND** Unchecking a subtask reverts a done task back to in_progress and moves a completed Todo out of completed when reopened.

#### Scenario: Automatic failed state and recovery
- **GIVEN** a planned Todo with active or pending tasks
- **WHEN** a task is marked failed
- **THEN** the Todo automatically transitions to failed while remaining editable and deletable
- **AND** Clearing the failure automatically transitions the Todo back to planned or completed if all non-cancelled tasks are done and verified.

#### Scenario: Overview grouped Todos feed and Show New toggle
- **GIVEN** new, planned, failed, and completed Todos
- **WHEN** the user views Overview `/` and toggles the Show New checkbox
- **THEN** Show New starts unchecked hiding new Todos, active planned/failed Todos appear above a horizontal divider and completed below without a progress ring, and checking Show New prepends new Todos above a top horizontal divider
- **AND** Unchecking Show New removes the New section and divider immediately while preserving scroll batching.

#### Scenario: Verified spec run gate blocks premature Todo completion
- **GIVEN** a planned Todo whose non-cancelled tasks are all done on an unverified snapshot
- **WHEN** the last task becomes done or complete is invoked before `spec run` passes
- **THEN** the Todo remains planned with explicit completion_blocked feedback and manual complete is rejected
- **AND** Once `spec run` verifies the current snapshot, manual or automatic completion transitions the Todo to completed.

#### Scenario: Blocked approval link and cancelled task exclusion
- **GIVEN** a planned Todo with a valid workflow_id per task
- **WHEN** an agent marks one task blocked with `--approval APR-054` and another task cancelled
- **THEN** the blocked task surfaces its APR-### link in `/todos/{id}#plan` and `BLOCKED` badge on Overview, and cancelling an unnecessary task updates active progress without blocking completion
- **AND** Cancelling a task excludes it from progress calculations and completion blockers.

#### Scenario: Human Notes to Agent Plan flow and smart prompt copy
- **GIVEN** A Todo in `/todos/{id}` transitioning from unplanned to planned and then having its notes edited
- **WHEN** The user switches views and clicks the smart Agent Prompt copy button in each state
- **THEN** The top bar shows the directional `Human Notes` -> `Agent Plan` flow with `Activity` and `Linked work` inside `Agent Plan`, and the smart copy button switches icons and copies the create, implement, and modify (ending in `:`) prompts accordingly
- **AND** Customizing any of the three prompt templates in `/settings` immediately updates the copied text.

#### Scenario: Unified composer, LIVE capture frame, distinct Highlight icon, and Todo list metadata
- **GIVEN** An editable Todo with notes, live tab sharing, and multiple Todos on `/todos` and `/`
- **WHEN** The user opens `/todos`, starts tab sharing, opens the screenshot editor, and views Overview `/`
- **THEN** The composer integrates drag-and-drop under `Add text` and `Share tab` without a paperclip button, live sharing shows a red border with a flush top-left `LIVE` badge, `/todos` rows show task counts, percentage, and created/updated dates, and Overview rows show state-based dates
- **AND** In the screenshot annotator, `Highlight` renders a distinct chisel-tip highlighter SVG icon clearly separated from `Pen`.

#### Scenario: PlanTask spec_ids validation, clickable spec chips, and E504 traceability
- **GIVEN** a Todo v2 plan whose tasks declare spec_ids referencing existing repository specifications
- **WHEN** the plan is published, viewed on /todos/{id}#plan, or validated by spec inspect / spec run
- **THEN** unknown spec_ids are rejected on publish, valid spec_ids render as clickable /specs/{id} links inside each task card, and active (in_progress or done) tasks in open Todos satisfy E504 traceability for their declared specs
- **AND** Clicking a task workflow chip navigates to /workflows/{workflow_id}, and planned/completed/failed Todos open on Agent Plan by default.

#### Scenario: Auto-unblock blocked PlanTask on HITL approval
- **GIVEN** An open Todo has a PlanTask in blocked status referencing APR-075 and another blocked task referencing APR-076
- **WHEN** The user approves APR-075 via /approvals or spec approvals approve APR-075
- **THEN** The task referencing APR-075 automatically transitions to in_progress with approval_id cleared and an activity entry recorded, the task referencing APR-076 stays blocked, and compute_snapshot() remains unchanged
- **AND** Rejecting or requesting changes on APR-076 leaves its linked task blocked.

#### Scenario: Reference a pin from an image description
- **GIVEN** Two images that both contain pin 1
- **WHEN** The user inserts pin 1 in the description of the second image and activates the rendered reference
- **THEN** The second image is revealed with its pin highlighted
- **AND** The CLI returns the inserted reference with that pin only
- **AND** Duplicating the image makes the copied reference point to the copy

#### Scenario: Task blocked after its approval was given
- **GIVEN** APR-001 is already approved
- **WHEN** an agent marks a plan task blocked with approval APR-001
- **THEN** the task is stored as in_progress without an approval ID and the activity log contains auto_unblock

#### Scenario: Lower the priority of a new Todo
- **GIVEN** two new Todos on /todos
- **WHEN** the user selects Low on the more recent one
- **THEN** it moves below the other one under a Low priority heading and its revision and dates stay unchanged
- **AND** The next `spec todo list` and `spec todo show` return the same output as before.

#### Scenario: Hide low priority Todos
- **GIVEN** Normal and Low new Todos and a planned Todo
- **WHEN** the user selects Normal in the priority filter
- **THEN** only Normal new Todos are listed and the planned Todo stays visible
- **AND** Reloading the page keeps the filter and Reset search clears it.

#### Scenario: Plan a Todo that has a priority
- **GIVEN** a new Todo with Low priority
- **WHEN** a plan is published for it
- **THEN** the Todo appears among the planned ones without a priority control
- **AND** Withdrawing the plan applies the previous priority again.

#### Scenario: Reveal the priority select
- **GIVEN** a list of new Todos and a mouse
- **WHEN** the pointer enters a row
- **THEN** only the select of that row fades in and the row does not move
- **AND** Leaving the row fades it out; with reduced motion the change is immediate.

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
- `B295` → `groundcontrol.cli.commands.todo.plan_tasks` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B296` → `groundcontrol.cli.commands.todo.set_task_status` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B297` → `groundcontrol.cli.commands.todo.set_subtask_done` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B299` → `groundcontrol.ir.todos.PlanSubtask` in `src/groundcontrol/ir/todos.py` (`resolved`)
- `B300` → `groundcontrol.ir.todos.PlanTask` in `src/groundcontrol/ir/todos.py` (`resolved`)
- `B301` → `groundcontrol.ir.todos.migrate_legacy_plan` in `src/groundcontrol/ir/todos.py` (`resolved`)
- `B302` → `groundcontrol.services.todos.task_progress` in `src/groundcontrol/services/todos.py` (`resolved`)
- `B303` → `groundcontrol.services.todos.plan_progress` in `src/groundcontrol/services/todos.py` (`resolved`)
- `B304` → `groundcontrol.cli.commands.todo.plan_next` in `src/groundcontrol/cli/commands/todo.py` (`resolved`)
- `B305` → `groundcontrol.services.todos.derive_todo_state` in `src/groundcontrol/services/todos.py` (`resolved`)
- `B306` → `groundcontrol.services.todos.TodoService.overview_feed` in `src/groundcontrol/services/todos.py` (`resolved`)
- `B307` → `groundcontrol.services.engine.GroundControlEngine.todo_feed` in `src/groundcontrol/services/engine.py` (`resolved`)
- `B308` → `groundcontrol.dashboard.components.progress_ring.render_progress_ring` in `src/groundcontrol/dashboard/components/progress_ring.py` (`resolved`)
- `B349` → `src/groundcontrol/dashboard/assets/css/todos.css` in `src/groundcontrol/dashboard/assets/css/todos.css` (`resolved`)
- `B350` → `src/groundcontrol/dashboard/assets/js/todos.js` in `src/groundcontrol/dashboard/assets/js/todos.js` (`resolved`)
- `B351` → `src/groundcontrol/dashboard/assets/js/todo_canvas.js` in `src/groundcontrol/dashboard/assets/js/todo_canvas.js` (`resolved`)
- `B352` → `src/groundcontrol/dashboard/assets/js/todo_editor.js` in `src/groundcontrol/dashboard/assets/js/todo_editor.js` (`resolved`)
- `B353` → `src/groundcontrol/dashboard/assets/js/todo_markdown.js` in `src/groundcontrol/dashboard/assets/js/todo_markdown.js` (`resolved`)
- `B364` → `src/groundcontrol/dashboard/assets/js/icon_button.js` in `src/groundcontrol/dashboard/assets/js/icon_button.js` (`resolved`)
- `B365` → `TodoService.inbox` in `src/groundcontrol/services/todos.py` (`resolved`)
- `B366` → `TodoService.set_priority` in `src/groundcontrol/services/todos.py` (`resolved`)

## Backlinks (Referenced By)

- [THM044 — Only planned, failed, and completed Todos have a published plan](../concepts/thm044-only-planned-failed-and-completed-todos-have-a-published-plan.md) (`formalizes`)
- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [THM045 — Deletion preserves stale and completed Todos](../concepts/thm045-deletion-preserves-stale-and-completed-todos.md) (`formalizes`)
- [THM046 — Agent evidence is independent of stroke samples](../concepts/thm046-agent-evidence-is-independent-of-stroke-samples.md) (`formalizes`)
- [THM047 — Marquee selection is independent of drag direction](../concepts/thm047-marquee-selection-is-independent-of-drag-direction.md) (`formalizes`)
- [THM057 — Overview Todo feed grouping, Show New filter, and 45-item prefix retention](../concepts/thm057-overview-todo-feed-grouping-show-new-filter-and-45-item-prefix-r.md) (`formalizes`)
- [THM058 — Todo completion requires verified spec run, excludes cancelled tasks, and tracks failure](../concepts/thm058-todo-completion-requires-verified-spec-run-excludes-cancelled-ta.md) (`formalizes`)
- [THM063 — Backward-chaining traceability gate soundness (E504)](../concepts/thm063-backward-chaining-traceability-gate-soundness-e504.md) (`formalizes`)
- [THM064 — Auto-unblock Todo plan tasks on HITL approval](../concepts/thm064-auto-unblock-todo-plan-tasks-on-hitl-approval.md) (`formalizes`)
- [THM069 — Blocked tasks resume whatever the order of block and approval](../concepts/thm069-blocked-tasks-resume-whatever-the-order-of-block-and-approval.md) (`formalizes`)
- [THM071 — Todo priority is absent from the agent view](../concepts/thm071-todo-priority-is-absent-from-the-agent-view.md) (`formalizes`)
- [THM072 — Todo page order and priority filter](../concepts/thm072-todo-page-order-and-priority-filter.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
