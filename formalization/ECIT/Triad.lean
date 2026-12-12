import Mathlib.Algebra.Group.Subgroup.Ker
import Mathlib.Data.Finset.Lattice.Fold
import Mathlib.GroupTheory.Perm.Basic

/-!
# ECIT — Capa 1: Álgebra de la Tríada ICE

Formalización del núcleo estructural de la Teoría de Invariancia Contextual Emergente (ECIT):
- Estructura `ICESystem` con operadores `Psi` (Síntesis Emergente) y `Phi` (Recontextualización).
- Recursión `ICE(n) -> ICE(n+1)` y estabilidad de puntos fijos.
- Teorema T3 (Axioma 1 ASMB): el núcleo de la acción sobre contextos preserva el contexto.
- Teorema T4: testigo constructivo de no conmutatividad operacional de `Psi`.
- Teorema T5: existencia de contexto mínimo `C_min(E)` sobre conjuntos finitos no vacíos.
-/

namespace ECIT

/-- Un sistema ICE tipado con espacios explícitos de Invariancia `I`, Contexto `C` y Emergencia `E`. -/
structure ICESystem (I C E : Type*) where
  /-- Operador de Síntesis Emergente Ψ : I × C → E -/
  Psi : I → C → E
  /-- Operador de Recontextualización Dinámica Φ : E × C → C -/
  Phi : E → C → C
  /-- Promoción recursiva I_{n+1} = promote(E_n) -/
  promote : E → I

/-- Estado instantáneo de la tríada ICE en el nivel `n`. -/
structure ICEState (I C E : Type*) where
  inv : I
  ctx : C
  emg : E

/-- Transición recursiva ICE(n) —(Ψ, Φ)→ ICE(n+1) bajo un contexto macro `c_macro`. -/
def step {I C E : Type*} (sys : ICESystem I C E) (c_macro : C)
    (s : ICEState I C E) : ICEState I C E :=
  let nextInv := sys.promote s.emg
  let nextCtx := sys.Phi s.emg c_macro
  { inv := nextInv
    ctx := nextCtx
    emg := sys.Psi nextInv nextCtx }

/-- Órbita discreta de niveles recursivos ICE(n). -/
def orbit {I C E : Type*} (sys : ICESystem I C E) (c_macro : C)
    (s₀ : ICEState I C E) : ℕ → ICEState I C E
  | 0 => s₀
  | n + 1 => step sys c_macro (orbit sys c_macro s₀ n)

/-- Si `s₀` es un punto fijo de la transición ICE, toda la jerarquía recursiva permanece invariante. -/
theorem orbit_fixed_point {I C E : Type*} (sys : ICESystem I C E) (c_macro : C)
    (s₀ : ICEState I C E) (hfix : step sys c_macro s₀ = s₀) :
    ∀ n : ℕ, orbit sys c_macro s₀ n = s₀ := by
  intro n
  induction n with
  | zero => rfl
  | succ k ih =>
      simp only [orbit, ih, hfix]

/-! ### Teorema T3 — Axioma 1 (ASMB): Estabilidad del núcleo de simetría -/

/-- Dada una acción de grupo `φ : G →* Perm C` sobre el espacio de contextos,
    todo elemento del subgrupo núcleo `φ.ker` deja invariante cualquier contexto `c`. -/
theorem invariant_subgroup_preserves_context
    {G C : Type*} [Group G] (φ : G →* Equiv.Perm C)
    (g : G) (hg : g ∈ φ.ker) (c : C) :
    φ g c = c := by
  rw [MonoidHom.mem_ker] at hg
  rw [hg]
  rfl

/-! ### Teorema T4 — Testigo constructivo de no conmutatividad operacional -/

/-- Aplicación secuencial de dos contextos `c₁` seguido de `c₂` sobre una invariancia `i`. -/
def applyTwoContexts {I C E : Type*} (sys : ICESystem I C E)
    (i : I) (c₁ c₂ : C) : E :=
  let e₁ := sys.Psi i c₁
  let i₂ := sys.promote e₁
  let c₂' := sys.Phi e₁ c₂
  sys.Psi i₂ c₂'

/-- Existen sistemas ICE bien tipados donde el orden de aplicación contextual no conmuta:
    `applyTwoContexts sys i c₁ c₂ ≠ applyTwoContexts sys i c₂ c₁`. -/
theorem exists_noncommutative_ice :
    ∃ (sys : ICESystem ℕ ℕ ℕ) (i c₁ c₂ : ℕ),
      applyTwoContexts sys i c₁ c₂ ≠ applyTwoContexts sys i c₂ c₁ := by
  refine ⟨{ Psi := fun i c => 2 * i + c
            Phi := fun e c => e + c
            promote := fun e => e }, 1, 0, 1, ?_⟩
  decide

/-! ### Teorema T5 — Existencia de Contexto Mínimo `C_min(E)` -/

/-- Sobre cualquier conjunto finito no vacío de contextos admisibles `admissible : Finset C`,
    existe un contexto de dimensión mínima `c_min ∈ admissible`. -/
theorem exists_min_context {C : Type*} (dim : C → ℕ)
    (admissible : Finset C) (hne : admissible.Nonempty) :
    ∃ c_min ∈ admissible, ∀ c ∈ admissible, dim c_min ≤ dim c := by
  exact Finset.exists_min_image admissible dim hne

end ECIT
