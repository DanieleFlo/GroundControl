---
name: groundcontrol-lean4-formal
description: Finding the Lean 4 code that exists (`spec formal neighbors`), reusing its definitions, writing complete proofs in `formal/` that quote their requirement, and pairing them with conformance tests. Activate before formalizing a specification, when changing a Lean definition, or when fixing Lean diagnostics (`E301`-`E305`, `E503`, `W301`-`W304`).
managed-by: groundcontrol
---

# Lean 4: Find, Reuse, Quote, Prove, Check

A proof is about the **model**. That the Python code obeys the model is shown by **conformance tests**. Never present one as the other.

## 1. Read the requirement, then the Lean code that exists

```bash
spec context --spec S012                       # the specification, with the Lean code to reuse
spec formal neighbors S012                     # the full list, with the reason of each choice
spec formal neighbors --file spec.json         # for a specification that is not saved yet
spec formal get THM003                         # one theorem: proof, uses, used by, quotations
spec impact Shop.Cart.total                    # what rests on a definition, before you change it
```

`neighbors` joins links between specifications, links between proofs, words and meaning. `about_this` lists what already proves something about the specification: extend it before adding a theorem beside it.

## 2. Decide what to share

- **Reuse** a definition when both requirements speak of the same thing. If one of them changes, both proofs must feel it.
  `S012` limits the total of a cart and `Shop.Cart.total` exists: `import Shop.Cart` and state the limit on `Cart.total`.
- **Move** a definition to a shared module when a second file needs it. Keep its name and import it from both.
  `Money` is defined in `Orders.lean` and refunds need it: move it to `Shop/Money.lean`.
- **Keep separate** what only looks alike, and record why, so that nobody asks again.
  A retry limit and a page size are both numbers with a maximum. In the comment of the theorem: `Kept separate: the limit of retries and the size of a page change for different reasons.`

Never connect two proofs only to have a link. A definition that repeats another one under a new name is worse than either choice: the two drift apart and no proof notices.

## 3. Write definitions, then quote the requirement

```lean
import Shop.Cart

namespace Shop.Discount

open Shop.Cart

/-- The price after a discount in percent. -/
def discounted (percent : Nat) (cart : Cart) : Nat :=
  cart.total - cart.total * percent / 100

/-- [S012 REQ-02] «a discount MUST NOT raise the price»

Reading adopted: the price is the total before shipping.

Not modelled: rounding to cents. -/
theorem discounted_le_total (percent : Nat) (cart : Cart) :
    discounted percent cart ≤ cart.total :=
  Nat.sub_le _ _

end Shop.Discount
```

- The quotation is `[<spec> <requirement>] «exact words»`, and `[…]` stands for words left out. When the requirement changes, `E305` points here: read it again, correct the theorem, then the words.
- `Reading adopted:` says which meaning you chose when the text allows more than one. `Not modelled:` says what the model leaves out. `spec formal get` shows both.
- If the text allows two readings that behave differently, the specification is unclear: ask, do not choose in silence.

## 4. Prove properties, not examples

Look for what must hold for **every** input:

- **Conservation:** nothing is lost or counted twice. The parts add up to the whole.
- **Monotonicity:** more of this never gives less of that.
- **Thresholds:** what happens just below, at and just above a limit.
- **Two rules together:** when both apply, do they agree, or which one wins?

One computed case is a good complement, never the only theorem. Do not prove `True`, `x = x` or a restatement of the definition. If a hypothesis can never hold, the theorem says nothing: show one case that satisfies it.

These never pass, in any file: an unfinished proof (`sorry`, `admit`), a declared `axiom`, and `native_decide`, which trusts the compiler and not only the kernel. Comments may contain those words.

## 5. Register the theorem

```bash
spec formal create --kind theorem --title "A discount never raises the price" \
  --path formal/Shop/Discount.lean --lean-theorem Shop.Discount.discounted_le_total \
  --formalizes S012
```

- `--lean-theorem` takes the **full name**. The module is filled in for you.
- Links between Lean artifacts are read from the proofs: do not add `--depends-on` for them. Only `--formalizes` is declared by hand.
- The answer contains `lean_code` and `advice`. Follow the advice, or write `Kept separate: <reason>` in the comment of the theorem.
- An active artifact must formalize a grounded specification or be used by one that does (`E503`).

## 6. Check, then read it a second time

```bash
export PATH="$HOME/.elan/bin:$PATH"            # PowerShell: $env:PATH = "$env:USERPROFILE\.elan\bin;$env:PATH"
(cd formal && lake build)
spec inspect                                   # fast, and says if the kernel had checked these files
spec run                                       # builds every Lean file and asks the kernel for the axioms
```

| Code | Meaning | What to do |
|---|---|---|
| `E301` | The Lean project does not build | Fix the first error of `lake build` |
| `E302`, `E303` | Unfinished proof, or an axiom that Lean does not provide | Complete the proof; make the assumption a hypothesis |
| `E304` | Lean never checked this theorem | Import the file from the library, or correct the name in the artifact |
| `E305` | The quoted words are no longer in the requirement | Read the requirement again, then correct theorem and quotation |
| `W301` | A definition changed and these theorems rest on it | They are still proved, but can say something else: read each one |
| `W302` | A recorded link that the proof does not have | Remove the link |
| `W303`, `W304` | No quotation, or nothing shared with close code | Quote the requirement; share the code or write why not |

Then read the quotation and the statement side by side, without looking at the proof: would someone who knows only the theorem write the same requirement? A proof that Lean accepts can still answer the wrong question.

## 7. Conformance test

Pair each theorem with a Python test in `tests/` that runs the real code on the same transitions, limits and edge cases, and link it with `spec bind` or a `verifies` edge.
