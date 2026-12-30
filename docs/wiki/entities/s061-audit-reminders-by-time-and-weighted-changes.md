---
id: S061
kind: spec
category: entities
scope: groundcontrol.audits
revision: 2
status: active
effective_policy: mutable
policy_source: S061
---

# S061 — Audit reminders by time and weighted changes

Remind the user to repeat an audit after a chosen time or amount of change, without ever starting it.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.audits` | **Effective Policy:** `mutable` (from `S061`)


**Chapters**

- L40-42 ~73 tok Requirement: R01 (`ubiquitous`) — Each audit reminder MUST have a unique ID (AUD-####), a nonblank title and prompt, at…
- L44-46 ~66 tok Requirement: R02 (`state_driven`) — WHILE at least one configured limit is reached since the last reset of a reminder and the…
- L48-50 ~45 tok Requirement: R03 (`event_driven`) — WHEN a reminder is reset, the service SHALL restart its time and points from zero and…
- L52-54 ~54 tok Requirement: R04 (`event_driven`) — WHEN a reminder is postponed to a future time, it SHALL NOT be due before that time while…
- L56-58 ~119 tok Requirement: R05 (`event_driven`) — WHEN spec run passes, the service SHALL compare covered or bound source files and active…
- L60-62 ~45 tok Requirement: R06 (`unwanted`) — IF recording changes or notifying fails, the result of spec run and the lockfile MUST NOT…
- L64-66 ~75 tok Requirement: R07 (`event_driven`) — WHEN a reminder becomes due, the service SHALL emit exactly one notification until it is…
- L68-70 ~36 tok Requirement: R08 (`ubiquitous`) — A reminder SHALL only suggest an audit. GroundControl MUST NOT start one or create an…
- L72-74 ~77 tok Requirement: R09 (`ubiquitous`) — The dashboard and the CLI SHALL offer the same validated operations (create, list, show…
- L76-78 ~60 tok Requirement: R10 (`ubiquitous`) — Reminders and the ledger SHALL be stored as local operational data. Changing them MUST…
- L80-82 ~77 tok Requirement: R11 (`ubiquitous`) — The /audits page SHALL list due reminders first and then those closest to a limit, show…
- L84-86 ~114 tok Requirement: R12 (`event_driven`) — WHEN the user copies the audit prompt of a reminder from the list or its page, the…
- L88-128 ~370 tok Scenarios — GIVEN a reminder every 30 days that was last reset 30 days ago
- L130-133 ~46 tok Assumptions — A change is a difference between two passing runs, not a Git commit.
- L135-138 ~26 tok Out Of Scope — Starting audits automatically.

## Requirements

### Requirement: R01 (`ubiquitous`)

Each audit reminder MUST have a unique ID (AUD-####), a nonblank title and prompt, at least one existing Agent Workflow, a revision, and at least one positive limit: days, change points, or both. An invalid reminder MUST be rejected without saving anything.

### Requirement: R02 (`state_driven`)

WHILE at least one configured limit is reached since the last reset of a reminder and the reminder is not postponed, the reminder SHALL be due. Elapsed time and points SHALL count from its own last reset, or from its creation.

### Requirement: R03 (`event_driven`)

WHEN a reminder is reset, the service SHALL restart its time and points from zero and clear its postponement without changing other reminders.

### Requirement: R04 (`event_driven`)

WHEN a reminder is postponed to a future time, it SHALL NOT be due before that time while its elapsed time and points keep growing. WHEN it is edited, its last reset SHALL be kept.

### Requirement: R05 (`event_driven`)

WHEN `spec run` passes, the service SHALL compare covered or bound source files and active specifications with the previous passing run and record one ledger entry if any changed. Each changed file SHALL be worth 1 plus its complexity score divided by the complexity limit (1 without a score), and each affected specification 1, or 2 when its effective policy is approval_required or immutable. The first recorded run SHALL add no points.

### Requirement: R06 (`unwanted`)

IF recording changes or notifying fails, the result of `spec run` and the lockfile MUST NOT change, and the failure SHALL be reported as a warning.

### Requirement: R07 (`event_driven`)

WHEN a reminder becomes due, the service SHALL emit exactly one notification until it is reset, postponed, or no longer due, naming the audit and the limit reached and linking to it. Resetting, postponing or deleting it SHALL mark its unread notifications as read.

### Requirement: R08 (`ubiquitous`)

A reminder SHALL only suggest an audit. GroundControl MUST NOT start one or create an approval request for it.

### Requirement: R09 (`ubiquitous`)

The dashboard and the CLI SHALL offer the same validated operations (create, list, show, edit, postpone, reset, delete) without an approval gate, record who made each change, and reject a stale revision. `spec bootstrap` SHALL list due reminders without writing anything.

### Requirement: R10 (`ubiquitous`)

Reminders and the ledger SHALL be stored as local operational data. Changing them MUST NOT change the semantic snapshot, and SHALL refresh open dashboard pages. IDs of deleted reminders MUST NOT be reused.

### Requirement: R11 (`ubiquitous`)

The `/audits` page SHALL list due reminders first and then those closest to a limit, show progress toward each limit and the changes counted, let the user copy the ID, and disable every write action in read-only mode. The navigation SHALL show the number of due reminders.

### Requirement: R12 (`event_driven`)

WHEN the user copies the audit prompt of a reminder from the list or its page, the dashboard SHALL copy one sentence that an agent can follow without further context: it names the reminder ID and title and asks to read the reminder, track the audit in a Todo with its workflows, finish with a passing `spec run`, and then reset the timer. Copying MUST NOT change the reminder and SHALL stay available in read-only mode.

## Scenarios

#### Scenario: Due by time
- **GIVEN** a reminder every 30 days that was last reset 30 days ago
- **WHEN** the reminders are evaluated
- **THEN** it is due and one notification is emitted

#### Scenario: Due by changes
- **GIVEN** a reminder every 60 points with 59 points since its last reset
- **WHEN** a verified run adds 2 points
- **THEN** it is due although its time limit is not reached

#### Scenario: Reset
- **GIVEN** a due reminder and another one with 10 points
- **WHEN** the first is reset
- **THEN** the first restarts from zero and the second still has 10 points

#### Scenario: Postpone
- **GIVEN** a due reminder
- **WHEN** it is postponed by one week
- **THEN** it is not due during that week and is notified again afterwards

#### Scenario: Edit
- **GIVEN** a reminder with 40 points and a limit of 60
- **WHEN** its limit is changed to 30 points
- **THEN** it keeps its 40 points and becomes due

#### Scenario: Delete
- **GIVEN** the reminder with the highest ID
- **WHEN** it is deleted and a new one is created
- **THEN** the new reminder receives a different ID

#### Scenario: No workflow
- **GIVEN** a new reminder without any workflow
- **WHEN** it is submitted
- **THEN** it is rejected and nothing is saved

#### Scenario: Copy the audit prompt
- **GIVEN** a due reminder on a read-only dashboard
- **WHEN** the user copies its audit prompt
- **THEN** the clipboard holds the sentence with its ID and title, and the reminder is unchanged

## Assumptions

- A change is a difference between two passing runs, not a Git commit.
- When neither the dashboard nor `spec run` is active, a time limit is noticed at the next start.

## Out Of Scope

- Starting audits automatically.
- Limits restricted to some folders or specifications.

## Code Bindings

- `B368` → `groundcontrol.cli.commands.reminder.list_reminders` in `src/groundcontrol/cli/commands/reminder.py` (`resolved`)
- `B369` → `groundcontrol.cli.commands.reminder.show` in `src/groundcontrol/cli/commands/reminder.py` (`resolved`)
- `B370` → `groundcontrol.cli.commands.reminder.create` in `src/groundcontrol/cli/commands/reminder.py` (`resolved`)
- `B371` → `groundcontrol.cli.commands.reminder.edit` in `src/groundcontrol/cli/commands/reminder.py` (`resolved`)
- `B372` → `groundcontrol.cli.commands.reminder.postpone` in `src/groundcontrol/cli/commands/reminder.py` (`resolved`)
- `B373` → `groundcontrol.cli.commands.reminder.reset` in `src/groundcontrol/cli/commands/reminder.py` (`resolved`)
- `B374` → `groundcontrol.cli.commands.reminder.delete` in `src/groundcontrol/cli/commands/reminder.py` (`resolved`)
- `B375` → `groundcontrol.dashboard.pages.audits.register_audits_pages` in `src/groundcontrol/dashboard/pages/audits.py` (`resolved`)
- `B376` → `groundcontrol.ir.audits.AuditSettings` in `src/groundcontrol/ir/audits.py` (`resolved`)
- `B377` → `groundcontrol.ir.audits.AuditActivity` in `src/groundcontrol/ir/audits.py` (`resolved`)
- `B378` → `groundcontrol.ir.audits.AuditReminder` in `src/groundcontrol/ir/audits.py` (`resolved`)
- `B379` → `groundcontrol.ir.audits.ChangeItem` in `src/groundcontrol/ir/audits.py` (`resolved`)
- `B380` → `groundcontrol.ir.audits.ChangeEntry` in `src/groundcontrol/ir/audits.py` (`resolved`)
- `B381` → `groundcontrol.ir.audits.ChangeBaseline` in `src/groundcontrol/ir/audits.py` (`resolved`)
- `B382` → `groundcontrol.services.audits.parse_moment` in `src/groundcontrol/services/audits.py` (`resolved`)
- `B383` → `groundcontrol.services.audits.AuditReminderService` in `src/groundcontrol/services/audits.py` (`resolved`)
- `B384` → `groundcontrol.services.change_points.file_points` in `src/groundcontrol/services/change_points.py` (`resolved`)
- `B385` → `groundcontrol.services.change_points.spec_points` in `src/groundcontrol/services/change_points.py` (`resolved`)
- `B386` → `groundcontrol.services.change_points.score_changes` in `src/groundcontrol/services/change_points.py` (`resolved`)
- `B387` → `groundcontrol.services.change_points.fingerprint_sources` in `src/groundcontrol/services/change_points.py` (`resolved`)
- `B388` → `groundcontrol.storage.audits.AuditStore` in `src/groundcontrol/storage/audits.py` (`resolved`)
- `B389` → `groundcontrol.storage.local.LocalDatabase` in `src/groundcontrol/storage/local.py` (`resolved`)
- `B390` → `src/groundcontrol/dashboard/assets/css/audits.css` in `src/groundcontrol/dashboard/assets/css/audits.css` (`resolved`)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [THM074 — An audit reminder is due exactly when a limit is reached and it is not postponed](../concepts/thm074-an-audit-reminder-is-due-exactly-when-a-limit-is-reached-and-it-.md) (`formalizes`)
- [THM075 — More time or changes never make a due audit reminder not due](../concepts/thm075-more-time-or-changes-never-make-a-due-audit-reminder-not-due.md) (`formalizes`)
- [THM076 — Resetting an audit reminder restarts only that reminder](../concepts/thm076-resetting-an-audit-reminder-restarts-only-that-reminder.md) (`formalizes`)
- [THM077 — Audit reminders leave the semantic snapshot unchanged](../concepts/thm077-audit-reminders-leave-the-semantic-snapshot-unchanged.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
