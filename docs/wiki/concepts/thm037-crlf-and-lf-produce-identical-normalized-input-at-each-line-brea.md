---
id: THM037
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# THM037 — CRLF and LF produce identical normalized input at each line break

CRLF and LF produce identical normalized input at each line break

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Storage.checkout_newline_invariant
- **Module:** GroundControl.Storage
- **Path:** formal/GroundControl/Storage.lean
- **Statement:** CRLF and LF produce identical normalized input at each line break

## Outgoing Relations

- `formalizes` → [S037 — Make snapshot verification portable across Git line endings](../entities/s037-make-snapshot-verification-portable-across-git-line-endings.md)

## Backlinks (Referenced By)

- [FM004 — GroundControl.Storage Formal Model](../entities/fm004-groundcontrol-storage-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
