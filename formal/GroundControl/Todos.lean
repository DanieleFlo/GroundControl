import GroundControl.Governance

/-! S044. Valid represents possession of a validated published plan.
Draft saves and link edits preserve this projection. -/
namespace GroundControl.Todos

inductive State where | fresh | planned | failed | completed
  deriving DecidableEq

inductive Step : State → Bool → State → Bool → Prop where
  | publish : Step .fresh false .planned true
  | publishFailed : Step .fresh false .failed true
  | publishCompleted : Step .fresh false .completed true
  | revise : Step .planned true .planned true
  | fail : Step .planned true .failed true
  | failKeep : Step .failed true .failed true
  | recover : Step .failed true .planned true
  | autoComplete : Step .planned true .completed true
  | autoCompleteFromFailed : Step .failed true .completed true
  | withdraw : Step .planned true .fresh false
  | withdrawFailed : Step .failed true .fresh false
  | finish : Step .planned true .completed true
  | reopen : Step .completed true .planned true
  | edit (s valid) : Step s valid s valid

inductive Reachable : State → Bool → Prop where
  | create : Reachable .fresh false
  | next {s v t w} : Reachable s v → Step s v t w → Reachable t w

/-- [S044 R01] «Planned, failed, and completed records MUST have a published plan» -/
theorem published_iff_planned_or_completed {s v} (h : Reachable s v) :
    v = true ↔ s = .planned ∨ s = .failed ∨ s = .completed := by
  induction h with
  | create => simp
  | next _ step ih => cases step <;> first | exact ih | decide

/- Deletion removes the record from the collection, outside the publication state machine. -/
def afterDelete (s : State) (current submitted : Nat) : Option State :=
  if submitted = current ∧ s ≠ .completed then none else some s

/-- [S044 R06] «WHEN deletion is confirmed for an editable Todo at its current revision»
[S044 R04] «MUST reject the entire edit»

Not modelled: the rest of an edit. Only the deletion of a stale revision is refused here. -/
theorem deletion_guard (s : State) (current submitted : Nat) :
    (afterDelete s current submitted = none ↔
      submitted = current ∧ (s = .fresh ∨ s = .planned ∨ s = .failed)) ∧
    (submitted ≠ current ∨ s = .completed → afterDelete s current submitted = some s) := by
  cases s <;> by_cases h : submitted = current <;> simp [afterDelete, h]

/- Plan task status, cancelled exclusion, verified `spec run` gate, and derived Todo state. -/
inductive TaskStatus where | pending | in_progress | blocked | done | failed | cancelled
  deriving DecidableEq

def deriveTodoState (tasks : List TaskStatus) (verified : Bool) : State :=
  if tasks.isEmpty then .fresh
  else if TaskStatus.failed ∈ tasks then .failed
  else
    let active := tasks.filter (fun t => t != TaskStatus.cancelled)
    if !active.isEmpty && active.all (fun t => t == TaskStatus.done) && verified then .completed
    else .planned

/-- [S044 R19] «WHEN any task is failed, the Todo SHALL automatically transition to failed»
[S044 R19] «IF AND ONLY IF the current workspace snapshot is verified by `spec run`»

Not modelled: subtasks, which decide when one task is done. -/
theorem completion_and_failure_invariants
    (tasks : List TaskStatus) (verified : Bool) (hne : tasks ≠ []) :
    (deriveTodoState tasks verified = .failed ↔ TaskStatus.failed ∈ tasks) ∧
    (deriveTodoState tasks verified = .completed →
      verified = true ∧
      (∃ t ∈ tasks, t = TaskStatus.done) ∧
      (∀ t ∈ tasks, t = TaskStatus.done ∨ t = TaskStatus.cancelled)) ∧
    (verified = false → deriveTodoState tasks verified ≠ .completed) := by
  have hempty : tasks.isEmpty = false := by
    cases tasks with
    | nil => contradiction
    | cons _ _ => rfl
  refine ⟨?_, ?_, ?_⟩
  · by_cases hf : TaskStatus.failed ∈ tasks
    · simp [deriveTodoState, hempty, hf]
    · dsimp [deriveTodoState]
      simp only [hempty, Bool.false_eq_true, ↓reduceIte, hf]
      split <;> simp
  · intro hc
    by_cases hf : TaskStatus.failed ∈ tasks
    · simp [deriveTodoState, hempty, hf] at hc
    · dsimp [deriveTodoState] at hc
      simp only [hempty, Bool.false_eq_true, ↓reduceIte, hf] at hc
      split at hc
      · rename_i hcond
        simp only [Bool.and_eq_true, Bool.not_eq_true'] at hcond
        rcases hcond with ⟨⟨hact_ne, hall⟩, hver⟩
        refine ⟨hver, ?_, ?_⟩
        · cases hfilt : tasks.filter (fun t => t != TaskStatus.cancelled) with
          | nil => simp [hfilt] at hact_ne
          | cons head tail =>
            have hhead_mem : head ∈ tasks.filter (fun t => t != TaskStatus.cancelled) := by
              simp [hfilt]
            have hhead_in : head ∈ tasks := (List.mem_filter.mp hhead_mem).1
            have hhead_done : (head == TaskStatus.done) = true :=
              List.all_eq_true.mp hall head hhead_mem
            exact ⟨head, hhead_in, beq_iff_eq.mp hhead_done⟩
        · intro t ht
          by_cases hcanc : t = TaskStatus.cancelled
          · exact Or.inr hcanc
          · have hmem : t ∈ tasks.filter (fun x => x != TaskStatus.cancelled) :=
              List.mem_filter.mpr ⟨ht, by simp [hcanc]⟩
            exact Or.inl (beq_iff_eq.mp (List.all_eq_true.mp hall t hmem))
      · cases hc
  · intro hv hc
    subst hv
    simp [deriveTodoState, hempty] at hc
    split at hc
    · simp at hc
    · simp at hc

/- The CLI reads rendered paths, captions and pins. Editing metadata stays local. -/
structure EvidenceBlock where
  rendered : String
  caption : String
  pins : List (Nat × String)
  strokes : List (List (Int × Int))

def agentEvidence (blocks : List EvidenceBlock) :=
  blocks.map fun b => (b.rendered, b.caption, b.pins)

/-- [S044 R08] «omitting coordinates, layer data, upload logs and event history» -/
theorem evidence_independent_of_strokes (blocks : List EvidenceBlock)
    (replace : EvidenceBlock → List (List (Int × Int))) :
    agentEvidence (blocks.map fun b => { b with strokes := replace b }) =
      agentEvidence blocks := by
  simp [agentEvidence, List.map_map, Function.comp_def]

/- Auto-unblock blocked Todo plan tasks when their linked HITL approval is approved. -/
inductive ApprovalDecision where | approved | rejected | changes_requested
  deriving DecidableEq

structure BlockedPlanTask where
  status : TaskStatus
  approvalId : Option String
  deriving DecidableEq

def unblockTaskOnDecision (decision : ApprovalDecision) (resolvedId : String)
    (task : BlockedPlanTask) : BlockedPlanTask :=
  if decision == .approved && task.status == .blocked && task.approvalId == some resolvedId then
    { status := .in_progress, approvalId := none }
  else
    task

/-- [S044 R25] «SHALL automatically unblock every blocked PlanTask […] whose approval_id matches
APR-### by transitioning task status to in_progress, clearing approval_id»
[S005 REQ-05] «SHALL NOT trigger approval listeners»

Not modelled: conflicts between specifications, where every decision releases the task. -/
theorem auto_unblock_on_approval_sound
    (decision : ApprovalDecision) (resolvedId : String) (task : BlockedPlanTask) :
    (decision = .approved → task.status = .blocked → task.approvalId = some resolvedId →
      unblockTaskOnDecision decision resolvedId task =
        { status := .in_progress, approvalId := none }) ∧
    (decision ≠ .approved → unblockTaskOnDecision decision resolvedId task = task) ∧
    ((task.status ≠ .blocked ∨ task.approvalId ≠ some resolvedId) →
      unblockTaskOnDecision decision resolvedId task = task) ∧
    (unblockTaskOnDecision decision resolvedId
      (unblockTaskOnDecision decision resolvedId task) =
        unblockTaskOnDecision decision resolvedId task) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hDec hSt hId
    simp [unblockTaskOnDecision, hDec, hSt, hId]
  · intro hNe
    cases decision <;> simp [unblockTaskOnDecision] at hNe ⊢
  · intro hCond
    cases hCond with
    | inl hSt => simp [unblockTaskOnDecision, hSt]
    | inr hId => simp [unblockTaskOnDecision, hId]
  · cases decision <;> cases hSt : task.status <;>
      by_cases hId : task.approvalId = some resolvedId <;>
      simp [unblockTaskOnDecision, hSt, hId]

/-- State of a task saved as blocked on approval `id`. -/
def blockTaskOn (id : String) : BlockedPlanTask :=
  { status := .blocked, approvalId := some id }

/-- Saving a Todo looks up the decision recorded for the approval a task waits on, if any. -/
def commitTask (decisionOf : String → Option ApprovalDecision) (task : BlockedPlanTask) :
    BlockedPlanTask :=
  match task.approvalId with
  | none => task
  | some id =>
    match decisionOf id with
    | none => task
    | some decision => unblockTaskOnDecision decision id task

/-- `THM069` (`S044`): a task resumes whether it is blocked before or after the approval, and
saving keeps it unchanged while its approval is pending or decided otherwise.

[S044 R28] «so that the result does not depend on whether the task was blocked before or after the
approval»

Not modelled: conflicts between specifications, where every decision releases the task. -/
theorem approval_release_order_independent
    (decisionOf : String → Option ApprovalDecision) (id : String) :
    (decisionOf id = some .approved →
      commitTask decisionOf (blockTaskOn id) = { status := .in_progress, approvalId := none } ∧
      commitTask decisionOf (blockTaskOn id) =
        unblockTaskOnDecision .approved id (blockTaskOn id)) ∧
    (decisionOf id ≠ some .approved →
      commitTask decisionOf (blockTaskOn id) = blockTaskOn id) ∧
    (∀ status, commitTask decisionOf { status := status, approvalId := none } =
      { status := status, approvalId := none }) := by
  refine ⟨?_, ?_, ?_⟩
  · intro h
    simp [commitTask, blockTaskOn, unblockTaskOnDecision, h]
  · intro h
    cases hd : decisionOf id with
    | none => simp [commitTask, blockTaskOn, hd]
    | some d => cases d <;> simp_all [commitTask, blockTaskOn, unblockTaskOnDecision]
  · intro status
    rfl

/-! ## User-only priority of new Todos -/

inductive Priority where | normal | low
  deriving DecidableEq

/-- One row of the Todo page. The priority has meaning only while `state` is `fresh`. -/
structure InboxItem where
  key : Nat
  state : State
  priority : Priority
  deriving DecidableEq

/-- What the CLI returns for a Todo: the priority is not part of it. -/
def agentItem (item : InboxItem) : Nat × State := (item.key, item.state)

/-- `THM071` (`S044`): choosing any priorities leaves the agent view unchanged.

[S044 R29] «MUST NOT appear in CLI output, JSON schemas, or unified search» -/
theorem agent_view_independent_of_priority (items : List InboxItem)
    (choose : InboxItem → Priority) :
    (items.map fun item => { item with priority := choose item }).map agentItem =
      items.map agentItem := by
  simp [agentItem, List.map_map, Function.comp_def]

/-- Position of a block on the page: new, new with low priority, planned, failed, completed. -/
def inboxRank (item : InboxItem) : Nat :=
  match item.state with
  | .fresh => if item.priority = .low then 1 else 0
  | .planned => 2
  | .failed => 3
  | .completed => 4

/-- An empty selection shows every level. Todos in other states ignore the selection. -/
def inboxShows (levels : List Priority) (item : InboxItem) : Bool :=
  item.state != .fresh || levels.isEmpty || levels.contains item.priority

/-- Stable ordering by block, applied to the filtered Todos before the page is cut. -/
def inbox (levels : List Priority) (items : List InboxItem) : List InboxItem :=
  (items.filter (inboxShows levels)).mergeSort fun a b => decide (inboxRank a ≤ inboxRank b)

/-- `THM072` (`S044`): the page loses and duplicates no shown Todo, keeps the blocks in order (so
low priority follows the other new Todos), and never filters out a Todo that is not new.

[S044 R29] «SHALL group Low Todos after the other `new` Todos without any setting»
[S044 R29] «MUST NOT be reordered among themselves or hidden by the priority filter» -/
theorem inbox_order_and_filter_sound (levels : List Priority) (items : List InboxItem) :
    (inbox levels items).Perm (items.filter (inboxShows levels)) ∧
    (inbox levels items).Pairwise (fun a b => inboxRank a ≤ inboxRank b) ∧
    (∀ item ∈ items, item.state ≠ .fresh → item ∈ inbox levels items) ∧
    (∀ item ∈ inbox levels items, item.state = .fresh → levels ≠ [] →
      item.priority ∈ levels) := by
  have perm : (inbox levels items).Perm (items.filter (inboxShows levels)) :=
    List.mergeSort_perm _ _
  refine ⟨perm, ?_, ?_, ?_⟩
  · have sorted := List.pairwise_mergeSort
      (le := fun a b : InboxItem => decide (inboxRank a ≤ inboxRank b))
      (by intro a b c; simp only [decide_eq_true_eq]; exact Nat.le_trans)
      (by intro a b; simp only [Bool.or_eq_true, decide_eq_true_eq]; exact Nat.le_total _ _)
      (items.filter (inboxShows levels))
    exact sorted.imp (by intro a b h; simpa using h)
  · intro item member state
    exact perm.mem_iff.mpr (List.mem_filter.mpr ⟨member, by simp [inboxShows, state]⟩)
  · intro item member state chosen
    have shown := (List.mem_filter.mp (perm.mem_iff.mp member)).2
    simpa [inboxShows, state, chosen] using shown

/-- Rows of one state on the page after `shown` of them were requested. -/
def inboxSection (levels : List Priority) (items : List InboxItem) (state : State) (shown : Nat) :
    List InboxItem :=
  ((inbox levels items).filter fun item => decide (item.state = state)).take shown

/-- `THM110` (`S044`): loading more of a section keeps the rows already shown as its beginning, adds
at most 45, never mixes states, and reaches every shown Todo of that state.

[S044 R30] «SHALL append up to 45 further rows of that state without a click, a repeated row or a
change of the scroll position»

Not modelled: the scroll position and the retry after a failed load. -/
theorem inbox_section_loading_sound (levels : List Priority) (items : List InboxItem)
    (state : State) (shown : Nat) :
    (inboxSection levels items state (shown + 45)).take shown = inboxSection levels items state shown ∧
    (inboxSection levels items state (shown + 45)).length ≤
      (inboxSection levels items state shown).length + 45 ∧
    (∀ item ∈ inboxSection levels items state shown, item.state = state) ∧
    (items.length ≤ shown → ∀ item ∈ items, item.state = state → inboxShows levels item = true →
      item ∈ inboxSection levels items state shown) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · simp [inboxSection, List.take_take]
  · simp only [inboxSection, List.length_take]
    omega
  · intro item member
    simpa using (List.mem_filter.mp (List.mem_of_mem_take member)).2
  · intro enough item member same visible
    have perm : (inbox levels items).Perm (items.filter (inboxShows levels)) :=
      List.mergeSort_perm _ _
    have short : ((inbox levels items).filter fun item => decide (item.state = state)).length ≤ shown :=
      Nat.le_trans (List.length_filter_le _ _)
        (Nat.le_trans (Nat.le_of_eq perm.length_eq) (Nat.le_trans (List.length_filter_le _ _) enough))
    rw [inboxSection, List.take_of_length_le short]
    exact List.mem_filter.mpr
      ⟨perm.mem_iff.mpr (List.mem_filter.mpr ⟨member, visible⟩), by simpa using same⟩

/-! What stands in the place of `TODO.md` before an export (S044 R33, R34). -/

inductive TodoFile where
  | missing
  | generated (text : String)
  | byHand (text : String)
  | link
  deriving DecidableEq

/-- The file after an export of `text`. A refused export returns the file as it was. -/
def exportTodos (force : Bool) (text : String) : TodoFile → TodoFile
  | .missing => .generated text
  | .generated _ => .generated text
  | .byHand old => if force then .generated text else .byHand old
  | .link => .link

/-- [S044 R34] «MUST leave it unchanged unless the caller explicitly asks to replace it»
[S044 R34] «MUST refuse a link or junction in its place in every case»
[S044 R33] «The file SHALL depend only on the Todos»

Not modelled: how the text is made from the Todos, and a failure while the file is written. -/
theorem export_keeps_files_of_others (force : Bool) (text : String) (file : TodoFile) :
    (∀ old, exportTodos false text (.byHand old) = .byHand old) ∧
    exportTodos force text .link = .link ∧
    exportTodos force text (exportTodos force text file) = exportTodos force text file ∧
    ((∃ old, file = .generated old) ∨ file = .missing →
      exportTodos force text file = .generated text) := by
  refine ⟨fun _ => rfl, rfl, ?_, ?_⟩
  · cases file <;> cases force <;> rfl
  · rintro (⟨_, rfl⟩ | rfl) <;> rfl

end GroundControl.Todos
