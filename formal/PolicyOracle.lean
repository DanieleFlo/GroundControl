import GroundControl.Graph

open GroundControl

/-- Order matches the Cartesian product in the differential test. -/
def main : IO Unit := do
  let modes : List PolicyMode := [.mutable, .inherit, .approval_required, .immutable]
  for grandparent in modes do
    for parent in modes do
      for child in modes do
        IO.println (policyRank (Graph.resolveEffectivePolicy child [parent, grandparent]))
