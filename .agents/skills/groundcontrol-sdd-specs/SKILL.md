---
name: groundcontrol-sdd-specs
description: Authoring and updating standardized SDD v1 specifications (OpenSpec + EARS + RFC 2119 + Given/When/Then + Design-by-Contract) comparing them with close specifications, and connecting them to code. Activate when creating or modifying spec, contract, invariant, constraint, requirement, or decision nodes.
managed-by: groundcontrol
---

# Standardized SDD v1 Specification Authoring

All active specification nodes (`spec`, `contract`, `invariant`, `constraint`, `requirement`, `decision`) MUST conform to the `sdd-v1` schema. Invalid payloads are rejected with `E101 INVALID_SCHEMA` (exit code `2`).

## 1. Inspect Schema Before Authoring

```bash
spec schema --kind contract
spec schema --kind invariant
spec schema --kind sdd
```

## 2. Compare Before You Write

Two specifications about the same subject that ask for different behavior are a bug that no test finds. The review exists to find them. It is a comparison, not a form to fill in.

1. Before writing, run `spec node neighbors --file new.json` (or `spec node neighbors <ID>`) and read the full text of each result. Look for the same subject with different behavior: another limit, another default, another order, another owner of the decision.
2. Prefer an update of the existing specification to a near copy. Write in `out_of_scope` what your specification does not decide, so that the next author does not have to guess.
3. Create or update the specification. If it has neighbors and the project requires the review, the answer has a `W507` warning with their full text. A new specification waits as a draft, and the new text of an active one waits outside it. `spec bind` and `spec run` refuse it until you decide.
4. Answer every neighbor in one command, with what you compared in your own words:

```bash
spec node review S080 --answer "S012|distinct|S012 limits uploads, this one limits downloads." --answer "S031|depends|Uses the retry rule of S031."
```

| Verdict | When | Example | What happens |
|---|---|---|---|
| `distinct` | Same words, another subject | "Delete a draft" and "Delete a user" | Nothing more |
| `refines` | Yours says in detail what the other one asks for | "Export invoices" and "Write amounts with two decimals" | Adds a `refines` link |
| `depends` | Yours needs the other one to hold | "Resume a download" and "Store the received part" | Adds a `depends_on` link |
| `duplicate` | The other one already says it | "Refunds need a receipt", written twice | Your text is discarded: update the other one |
| `conflict` | Both cannot hold, or nearly the same text asks for a different behavior | "Refunds need a receipt" and "Refunds are paid without a receipt" | The user decides in `/approvals`; the command ends with exit code 3 |

If a neighbor changes before you answer, your other answers are kept: answer only the ones in `unanswered`. If your own text changes, `changes_since_earlier_verdicts` shows what is different and each neighbor shows your `earlier_verdict`: confirm or change every one. A neighbor that you already received has only its title: `spec node review <ID>` repeats the full texts that need an answer.

If you are not sure that both can hold, read the code bound to the other one. If you are still not sure, answer `conflict`: the user decides, not you. You can also change your text, or give it up with `spec node review <ID> --discard`. After the user chooses to change an existing specification, read the selected IDs and the instruction with `spec approvals get <APR-ID>`, propose that update, then run `spec node review <ID>` again.

## 3. SDD v1 Required Structure

Every active spec payload requires:
- **`intent`:** Concise purpose statement.
- **EARS + RFC 2119 `requirements`:** At least one requirement using `--req "ID|pattern|Statement"` where:
  - `pattern` is one of: `ubiquitous`, `event_driven`, `state_driven`, `optional`, `unwanted`
  - `Statement` MUST include an uppercase RFC 2119 keyword (`SHALL`, `MUST`, `SHOULD`, `MAY`, `SHALL NOT`, `MUST NOT`).
- **BDD `scenarios`:** At least one Given/When/Then scenario using **4 pipe-separated fields**:
  `--scenario "Scenario Name|Given precondition|When action|Then expected outcome"` (optional 5th `|And also` field).
- **Kind-specific Design-by-Contract fields:**
  - `contract`: `--input`, `--output`, `--precondition`, `--postcondition`, `--error`
  - `invariant`: `--property`, `--domain`
  - `constraint`: `--rule`, `--rationale-text`
  - `decision`: `--rationale-text` (plus alternatives/consequences when relevant)

## 4. CLI Creation & Update Examples

```bash
spec node create \
  --id S001 --kind contract --scope myproj.feature --policy mutable \
  --title "Feature Contract Title" \
  --intent "Clear one-sentence purpose." \
  --req "R01|event_driven|WHEN X occurs, the system SHALL produce Y." \
  --scenario "Happy path|a clean state|X is triggered|Y is produced" \
  --input "x: InputType" --output "y: OutputType" \
  --precondition "x is valid" --postcondition "y satisfies invariant"
```

- For partial work-in-progress specs, use `--status draft` (relaxes strict validation until promoted to `active`).
- For updating structured payloads on Windows PowerShell 5.1, write a JSON patch file and pass `spec node update <ID> --file patch.json --rationale "..."` to avoid shell quote stripping.

## 5. Levels and Grounding

Use as many levels as the subject needs. Trunk, branch and leaf are names of roles, not three levels: `spec tree` numbers the levels from 0 at the top. The higher a specification is, the more abstract it is. A specification that has others below it says what must happen, and leaves files, classes and functions to the lower ones (`W509` gives this advice).

Every active spec MUST reach code (zero `E502` diagnostics):
- **With code of its own:** bind it to its symbols via `spec bind <SPEC_ID> --path <FILE> --symbol <SYMBOL>`.
- **Without code of its own:** connect it downward to a specification that reaches code, via `parent_of`, `constrains`, `applies_to` or `affects` (`spec edge add --from <PARENT> --to <CHILD> --type parent_of`), or via `refines` or `implements` from the lower one.
- **`depends_on` does not connect a specification to code.** It says that one specification needs another, and the grounding check does not follow it.
