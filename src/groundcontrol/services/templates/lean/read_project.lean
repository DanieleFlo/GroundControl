import Lean

/-!
Prints what the compiled modules of a project declare, as one JSON document.
Run with `lake env lean --run read_project.lean <module>...`. Only the named modules are walked:
going through the whole environment of Lean takes twenty times longer.
-/

open Lean

/-- The axioms that Lean itself provides. -/
def allowedAxioms : List Name := [``propext, ``Classical.choice, ``Quot.sound]

def names (found : Array Name) : Json := toJson (found.map toString)

/-- The axioms, except those of Lean, that a constant names in its type or in its value. -/
def forbidden (env : Environment) (used : Array Name) : Array Name :=
  used.filter fun n => match env.find? n with
    | some (.axiomInfo _) => !allowedAxioms.contains n
    | _ => false

def kindOf (env : Environment) : ConstantInfo → String
  | .thmInfo _ => "theorem"
  | .inductInfo v => if isStructure env v.name then "structure" else "inductive"
  | .ctorInfo _ => "constructor"
  | .axiomInfo _ => "axiom"
  | .recInfo _ => "recursor"
  | _ => "definition"

def describe (env : Environment) (local_ : NameSet) (module : Name) (info : ConstantInfo) : Json :=
  let value := info.value? (allowOpaque := true)
  let inType := info.type.getUsedConstants
  let inValue := (value.map (·.getUsedConstants)).getD #[]
  let extra := match info with
    | .inductInfo v => v.ctors.toArray
    | .ctorInfo v => #[v.induct]
    | _ => #[]
  let ranges := (declRangeExt.find? (level := .server) env info.name).map fun r =>
    toJson [r.range.pos.line, r.range.endPos.line]
  let shown := (privateToUserName? info.name).getD info.name
  Json.mkObj [
    ("id", toString info.name), ("name", toString shown), ("module", toString module),
    ("kind", kindOf env info), ("lines", ranges.getD Json.null),
    ("type_uses", names (inType.filter local_.contains)),
    ("value_uses", names ((inValue ++ extra).filter local_.contains)),
    ("type_hash", toString info.type.hash),
    ("value_hash", toString (hash (value.map (·.hash), extra.map toString))),
    ("axioms", names (forbidden env (inType ++ inValue)))]

/-- Libraries that come with Lean. Their theorems rest on its own axioms only. -/
def isBuiltIn (env : Environment) (n : Name) : Bool :=
  match env.getModuleIdxFor? n with
  | some i => [`Init, `Std, `Lean].contains (env.header.moduleNames[i.toNat]!).getRoot
  | none => false

/-- Forbidden axioms that the constants of the project reach, also through another library. -/
partial def reached (env : Environment) (start : Array Name) : Array Name := Id.run do
  let mut waiting := start
  let mut seen := NameSet.empty.insertMany start
  let mut found := #[]
  while !waiting.isEmpty do
    let n := waiting.back!
    waiting := waiting.pop
    let some info := env.find? n | continue
    let used := info.type.getUsedConstants ++
      ((info.value? (allowOpaque := true)).map (·.getUsedConstants)).getD #[]
    for u in used do
      if seen.contains u then continue
      seen := seen.insert u
      if !(forbidden env #[u]).isEmpty then found := found.push u
      if !isBuiltIn env u then waiting := waiting.push u
  return found

def readModules (wanted : Array Name) : IO Json := do
  let env ← importModules (wanted.map fun m => { module := m }) {}
  let mut found := #[]
  let mut imports := #[]
  let own := NameSet.empty.insertMany wanted
  let modules := (env.header.moduleNames.zip env.header.moduleData).filter (own.contains ·.1)
  let constants := NameSet.empty.insertMany (modules.flatMap (·.2.constNames))
  for (module, data) in modules do
    imports := imports.push (toString module, names (data.imports.map (·.module) |>.filter own.contains))
    for info in data.constants do
      found := found.push (describe env constants module info)
  return Json.mkObj [
    ("modules", Json.mkObj imports.toList), ("constants", Json.arr found),
    ("axioms", names (reached env constants.toArray))]

def main (args : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  IO.println (← readModules (args.toArray.map String.toName)).compress
