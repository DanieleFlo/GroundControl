import GroundControl.Core

/-!
# GroundControl.Flows Formal Model
Formalizes S054 invariants for Project Flows:
1. Deterministic, well-formed cluster tree membership.
2. Bottom-up sync drift propagation across cluster hierarchies.
3. Asymmetric human vs agent deletion & proposal HITL governance.
4. Snapshot invariance for flows, favorites, and prompt template preferences.
5. Lossless before/now version comparison graphs.
6. Disjoint and complete split between the favorites strip and the flow table.
7. The opened path from a specification to its code after a live refresh (S085).
-/

namespace GroundControl.Flows

/-- Semantic diff classification for a specification or node relative to baseline. -/
inductive SpecDiffKind where
  | unchanged
  | modified
  | removed
  | added
  deriving DecidableEq, Repr

/-- Aggregate sync state for a node, cluster, or flow. -/
inductive SyncState where
  | inSync
  | outOfSync
  deriving DecidableEq, Repr

/-- True iff a diff classification represents drift from the synced baseline. -/
def isDrift : SpecDiffKind → Bool
  | .unchanged => false
  | .modified => true
  | .removed => true
  | .added => true

/-- Combine child sync states bottom-up (logical OR over outOfSync). -/
def combineSync (states : List SyncState) : SyncState :=
  if states.any (fun s => s == .outOfSync) then .outOfSync else .inSync

/-- Recursive aggregate tree carrying leaf diff states and compound clusters. -/
inductive ClusterTree where
  | leaf (nodeId : Nat) (diffs : List SpecDiffKind)
  | cluster (clusterId : Nat) (children : List ClusterTree)

/-- Compute propagated sync state of a cluster tree bottom-up. -/
def treeSync : ClusterTree → SyncState
  | .leaf _ diffs =>
      if diffs.any isDrift then .outOfSync else .inSync
  | .cluster _ children =>
      combineSync (children.map treeSync)

/-- True iff any leaf inside a cluster tree carries a drifted spec diff. -/
def hasAnyDrift : ClusterTree → Bool
  | .leaf _ diffs => diffs.any isDrift
  | .cluster _ children => children.any hasAnyDrift

/-- Collect all leaf node identifiers in deterministic left-to-right order. -/
def collectLeaves : ClusterTree → List Nat
  | .leaf nodeId _ => [nodeId]
  | .cluster _ children => children.flatMap collectLeaves

/-- Deterministic tree well-formedness: every cluster has non-empty children. -/
def isWellFormed : ClusterTree → Bool
  | .leaf _ _ => true
  | .cluster _ children => !children.isEmpty && children.all isWellFormed

mutual
  /-- Mutual helper lemma proving `treeSync` matches `hasAnyDrift`. -/
  theorem treeSync_eq_outOfSync_iff_hasAnyDrift :
      ∀ (t : ClusterTree), (treeSync t = .outOfSync) ↔ (hasAnyDrift t = true)
    | .leaf _ diffs => by
        unfold treeSync hasAnyDrift
        cases h : diffs.any isDrift <;> simp
    | .cluster _ children => by
        unfold treeSync hasAnyDrift
        exact combineSync_list_iff children

  theorem combineSync_list_iff :
      ∀ (cs : List ClusterTree),
        (combineSync (cs.map treeSync) = .outOfSync) ↔ (cs.any hasAnyDrift = true)
    | [] => by simp [combineSync]
    | c :: rest => by
        have ihc := treeSync_eq_outOfSync_iff_hasAnyDrift c
        have ihr := combineSync_list_iff rest
        simp only [List.map_cons, combineSync, List.any_cons] at *
        cases hc : treeSync c with
        | outOfSync =>
            have hcd : hasAnyDrift c = true := ihc.mp hc
            simp [hcd]
        | inSync =>
            have hcd : hasAnyDrift c = false := by
              cases hv : hasAnyDrift c with
              | false => rfl
              | true =>
                  have := ihc.mpr hv
                  simp [hc] at this
            simpa [hcd] using ihr
end

/-- THM059: Determinism & Well-Formedness of cluster leaf extraction.

[S054 REQ-02] «SHALL deterministically group base-level flow nodes»

Not modelled: the clustering. The theorem only says that the leaves are a function of the tree. -/
theorem cluster_tree_deterministic_well_formed (t : ClusterTree) (hw : isWellFormed t = true) :
    collectLeaves t = collectLeaves t ∧
    (∀ (t' : ClusterTree), t = t' → collectLeaves t = collectLeaves t' ∧ isWellFormed t' = true) := by
  refine ⟨rfl, ?_⟩
  intro t' heq
  subst heq
  exact ⟨rfl, hw⟩

/-- THM060: Bottom-up sync propagation is sound and complete; clean baseline is always inSync.

[S054 REQ-03] «propagating out-of-sync state upward to containing nodes, clusters, and the flow
border» -/
theorem out_of_sync_iff_descendant_drift (t : ClusterTree) :
    (treeSync t = .outOfSync ↔ hasAnyDrift t = true) ∧
    (hasAnyDrift t = false → treeSync t = .inSync) := by
  have h := treeSync_eq_outOfSync_iff_hasAnyDrift t
  refine ⟨h, ?_⟩
  intro hfalse
  cases hs : treeSync t with
  | inSync => rfl
  | outOfSync =>
      have : hasAnyDrift t = true := h.mp hs
      simp [hfalse] at this

/-- Actor performing a Project Flow mutation. -/
inductive FlowActor where
  | human
  | agent
  deriving DecidableEq, Repr

/-- Outcome of a Project Flow deletion request. -/
inductive DeleteOutcome where
  | deleted
  | pendingApproval
  | blockedReadOnly
  deriving DecidableEq, Repr

/-- Outcome of a Project Flow proposal request. -/
inductive ProposeOutcome where
  | pendingApproval
  | blockedReadOnly
  deriving DecidableEq, Repr

/-- Governance policy for deleting a Project Flow. -/
def evaluateDelete (actor : FlowActor) (readOnly : Bool) : DeleteOutcome :=
  if readOnly then .blockedReadOnly
  else
    match actor with
    | .human => .deleted
    | .agent => .pendingApproval

/-- Governance policy for proposing a Project Flow. -/
def evaluatePropose (actor : FlowActor) (readOnly : Bool) : ProposeOutcome :=
  if readOnly then .blockedReadOnly
  else
    match actor with
    | .human => .pendingApproval
    | .agent => .pendingApproval

/-- THM061: Agent deletes and proposals require HITL approval; human deletes directly when writable.

[S054 REQ-05] «WHEN a human deletes a flow from the writable dashboard, the system SHALL delete it
directly» -/
theorem flow_governance_asymmetric_delete (actor : FlowActor) (readOnly : Bool) :
    (evaluateDelete .agent false = .pendingApproval) ∧
    (evaluateDelete .human false = .deleted) ∧
    (evaluateDelete actor true = .blockedReadOnly) ∧
    (evaluatePropose .agent false = .pendingApproval) ∧
    (readOnly = true → evaluatePropose actor readOnly = .blockedReadOnly) := by
  refine ⟨rfl, rfl, rfl, rfl, ?_⟩
  intro hr
  subst hr
  rfl

/-- The flows and preferences of a project, which are local data. -/
structure FlowData where
  flowsCount : Nat
  favoriteCount : Nat
  promptHash : Nat
  deriving DecidableEq, Repr

/-- Mutating flows, favorites, or prompt templates touches only non-snapshot fields. -/
def mutateFlows (w : Workspace FlowData) (newFlowsCount newFavoriteCount newPromptHash : Nat) :
    Workspace FlowData :=
  { w with localData := ⟨newFlowsCount, newFavoriteCount, newPromptHash⟩ }

/-- THM062: Project Flows, favorites, and prompt templates never invalidate the workspace snapshot.

[S054 REQ-01] «SHALL NOT alter `compute_snapshot()`»
[S054 REQ-08] «without mutating `compute_snapshot()`» -/
theorem flow_and_preferences_snapshot_invariant
    (w : Workspace FlowData) (f p t : Nat) :
    (mutateFlows w f p t).snapshot = w.snapshot := by
  rfl

/-- Side of a version comparison on which a flow element exists. -/
inductive Presence where
  | before
  | now
  | both
  deriving DecidableEq, Repr

/-- A node or connection identified by its ID together with its content digest.
A changed element has the same ID and different content, so it yields two entries. -/
structure FlowElement where
  elementId : Nat
  content : Nat
  deriving DecidableEq, Repr

/-- One entry of the merged comparison graph. -/
structure ComparisonEntry where
  element : FlowElement
  presence : Presence
  deriving DecidableEq, Repr

/-- Merge two versions into one graph that keeps both sides of every change. -/
def compareVersions (earlier later : List FlowElement) : List ComparisonEntry :=
  earlier.map (fun e => ⟨e, if e ∈ later then .both else .before⟩) ++
    (later.filter (fun e => decide (e ∉ earlier))).map (fun e => ⟨e, .now⟩)

/-- Elements shown by the Before view. -/
def beforeView (entries : List ComparisonEntry) : List FlowElement :=
  (entries.filter (fun c => c.presence != .now)).map (·.element)

/-- Elements shown by the Now view. -/
def nowView (entries : List ComparisonEntry) : List FlowElement :=
  (entries.filter (fun c => c.presence != .before)).map (·.element)

/-- THM065: The Before and Now views recover exactly the two compared versions.

[S054 REQ-04] «SHALL order them chronologically (lower version is before, higher version is now)
and render one comparison graph» -/
theorem comparison_recovers_both_versions (earlier later : List FlowElement) :
    (∀ e, e ∈ beforeView (compareVersions earlier later) ↔ e ∈ earlier) ∧
    (∀ e, e ∈ nowView (compareVersions earlier later) ↔ e ∈ later) := by
  constructor
  · intro e
    simp only [beforeView, compareVersions, List.mem_map, List.mem_filter, List.mem_append]
    constructor
    · rintro ⟨c, ⟨hc | hc, hp⟩, rfl⟩
      · obtain ⟨x, hx, rfl⟩ := hc
        exact hx
      · obtain ⟨x, _, rfl⟩ := hc
        simp at hp
    · intro he
      refine ⟨⟨e, if e ∈ later then .both else .before⟩, ⟨Or.inl ⟨e, he, rfl⟩, ?_⟩, rfl⟩
      by_cases h : e ∈ later <;> simp [h]
  · intro e
    simp only [nowView, compareVersions, List.mem_map, List.mem_filter, List.mem_append]
    constructor
    · rintro ⟨c, ⟨hc | hc, hp⟩, rfl⟩
      · obtain ⟨x, _, rfl⟩ := hc
        by_cases h : x ∈ later
        · exact h
        · simp [h] at hp
      · obtain ⟨x, hx, rfl⟩ := hc
        exact hx.1
    · intro he
      by_cases h : e ∈ earlier
      · exact ⟨⟨e, .both⟩, ⟨Or.inl ⟨e, h, by simp [he]⟩, by simp⟩, rfl⟩
      · exact ⟨⟨e, .now⟩, ⟨Or.inr ⟨e, ⟨he, by simp [h]⟩, rfl⟩, by simp⟩, rfl⟩

/-- Flows shown in the favorites preview strip. -/
def favoriteStrip (isFavorite : Nat → Bool) (flows : List Nat) : List Nat :=
  flows.filter isFavorite

/-- Flows shown in the scrollable table. -/
def flowTable (isFavorite : Nat → Bool) (flows : List Nat) : List Nat :=
  flows.filter (fun f => !isFavorite f)

/-- THM066: Every flow is listed in exactly one of the favorites strip and the table.

[S054 REQ-06] «non-favorite flows»
[S054 REQ-06] «containing every favorite» -/
theorem favorites_split_disjoint_complete (isFavorite : Nat → Bool) (flows : List Nat) (f : Nat) :
    (f ∈ flows ↔ f ∈ favoriteStrip isFavorite flows ∨ f ∈ flowTable isFavorite flows) ∧
    ¬ (f ∈ favoriteStrip isFavorite flows ∧ f ∈ flowTable isFavorite flows) := by
  simp only [favoriteStrip, flowTable, List.mem_filter]
  cases h : isFavorite f <;> simp

/-- Flows kept by any load: the first batch and everything already loaded. -/
def keptFlow (batch : Nat) (loaded ordered : List Nat) (f : Nat) : Bool :=
  decide (f ∈ ordered.take batch) || decide (f ∈ loaded)

/-- The next batch of flows that are not shown yet, in priority order. -/
def nextFlows (batch : Nat) (loaded ordered : List Nat) : List Nat :=
  (ordered.filter (fun f => !keptFlow batch loaded ordered f)).take batch

/-- Rows returned when the table grows by one batch. -/
def growFlowTable (batch : Nat) (loaded ordered : List Nat) : List Nat :=
  ordered.filter (fun f =>
    keptFlow batch loaded ordered f || decide (f ∈ nextFlows batch loaded ordered))

/-- THM070: Growing the table keeps the priority order, never duplicates a flow, keeps every
loaded flow that still exists, and adds at most one batch of new flows.

[S054 REQ-07] «loaded in batches while scrolling and ordered by priority» -/
theorem flow_table_growth_sound (batch : Nat) (loaded ordered : List Nat) :
    (growFlowTable batch loaded ordered).Sublist ordered ∧
    (ordered.Nodup → (growFlowTable batch loaded ordered).Nodup) ∧
    (∀ f, f ∈ loaded → f ∈ ordered → f ∈ growFlowTable batch loaded ordered) ∧
    (nextFlows batch loaded ordered).length ≤ batch := by
  refine ⟨List.filter_sublist, fun h => h.sublist List.filter_sublist, ?_, ?_⟩
  · intro f hl ho
    simp [growFlowTable, keptFlow, hl, ho]
  · simp [nextFlows, List.length_take, Nat.min_le_left]

/-! ## From a specification to its code (`S085`) -/

/-- Each step of a path is directly below the one before it. -/
def isPath {Item : Type} (below : Item → Item → Bool) : Item → List Item → Bool
  | _, [] => true
  | top, step :: rest => below top step && isPath below step rest

/-- What stays open after a refresh: the steps up to the first one that no longer exists there. -/
def keptPath {Item : Type} (below : Item → Item → Bool) : Item → List Item → List Item
  | _, [] => []
  | top, step :: rest => if below top step then step :: keptPath below step rest else []

/-- THM121: After a refresh the open path is the beginning of the earlier one, every step in it still
exists below the one before, and no longer beginning would be valid. So nothing that still exists
closes, and a path without changes stays as it is.

[S085 R07] «SHALL keep the opened path up to the first step that no longer exists» -/
theorem refresh_keeps_longest_valid_path {Item : Type} (below : Item → Item → Bool)
    (top : Item) (path : List Item) :
    keptPath below top path <+: path ∧
    isPath below top (keptPath below top path) = true ∧
    (∀ start, start <+: path → isPath below top start = true →
      start <+: keptPath below top path) := by
  induction path generalizing top with
  | nil => simp [keptPath, isPath]
  | cons step rest ih =>
    obtain ⟨begins, valid, longest⟩ := ih step
    by_cases exists_below : below top step = true
    · refine ⟨?_, ?_, ?_⟩
      · simpa [keptPath, exists_below] using begins
      · simp [keptPath, isPath, exists_below, valid]
      · intro start prefixed ok
        cases start with
        | nil => simp
        | cons first others =>
          obtain ⟨same, tail⟩ := List.cons_prefix_cons.mp prefixed
          subst same
          simp only [isPath, Bool.and_eq_true] at ok
          simpa [keptPath, exists_below] using longest others tail ok.2
    · refine ⟨by simp [keptPath, exists_below], by simp [keptPath, exists_below, isPath], ?_⟩
      intro start prefixed ok
      cases start with
      | nil => simp
      | cons first others =>
        obtain ⟨same, _⟩ := List.cons_prefix_cons.mp prefixed
        subst same
        simp only [isPath, Bool.and_eq_true] at ok
        exact absurd ok.1 exists_below

end GroundControl.Flows
