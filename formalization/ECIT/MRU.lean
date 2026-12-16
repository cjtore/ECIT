import Mathlib.Algebra.DirectSum.Basic
import Mathlib.LinearAlgebra.TensorProduct.Basic
import ECIT.Triad

/-!
# ECIT — Capa 5B: Meta-Axioma de Universalidad Relacional (MRU)

Formalización algebraica exacta del Meta-Axioma MRU (`paper/English/ecit_first_paper_en.md`,
Sec. 6):

  𝕌 = ⨁_{n ∈ 𝒪} (I_n ⊗_R C_n ⊗_R E_n)

donde `𝒪` indexa los niveles ontológicos y cada nivel `n : 𝒪` porta módulos de Invariancia `I n`,
Contexto `C n` y Emergencia `E n` sobre un anillo conmutativo `R`.

Resultados principales:
- Teorema T14a (`embedLevel_injective`): cada nivel ontológico `n ∈ 𝒪` se incrusta inyectivamente
  en el universo relacional `𝕌`.
- Teorema T14b (`universe_ext`): dos estados globales de `𝕌` coinciden si y solo si coinciden
  en todos los niveles ontológicos `n ∈ 𝒪`.
- Teorema T15 (`mru_universal_property`): propiedad universal de la suma directa relacional —
  toda familia coherente de observables aditivos por nivel induce un único observable global
  sobre `𝕌`.
-/

namespace ECIT

open scoped TensorProduct

section MRU

variable (R : Type*) [CommRing R]
variable {O : Type*} [DecidableEq O]
variable (I C E : O → Type*)
variable [∀ n, AddCommGroup (I n)] [∀ n, Module R (I n)]
variable [∀ n, AddCommGroup (C n)] [∀ n, Module R (C n)]
variable [∀ n, AddCommGroup (E n)] [∀ n, Module R (E n)]

/-- Espacio tensorial del nivel ontológico `n`: `(I_n ⊗_R C_n) ⊗_R E_n`. -/
abbrev LevelTensor (n : O) : Type _ :=
  (I n ⊗[R] C n) ⊗[R] E n

/-- Universo Relacional del Meta-Axioma MRU: `𝕌 = ⨁_{n ∈ 𝒪} (I_n ⊗_R C_n ⊗_R E_n)`. -/
abbrev RelationalUniverse : Type _ :=
  DirectSum O (LevelTensor R I C E)

/-- Incrustación canónica del nivel ontológico `n` dentro de `𝕌`. -/
noncomputable def embedLevel (n : O) :
    LevelTensor R I C E n →+ RelationalUniverse R I C E :=
  DirectSum.of (LevelTensor R I C E) n

/-! ### Teorema T14a — Inyectividad de cada nivel ontológico en `𝕌` -/

theorem embedLevel_injective (n : O) :
    Function.Injective (embedLevel R I C E n) := by
  exact DirectSum.of_injective n

/-! ### Teorema T14b — Determinación única por componentes de nivel -/

omit [DecidableEq O] in
theorem universe_ext {u v : RelationalUniverse R I C E} :
    u = v ↔ ∀ n : O, u n = v n := by
  exact DFinsupp.ext_iff

/-! ### Teorema T15 — Propiedad Universal del MRU -/

/-- Toda familia de observables aditivos por nivel `f : ∀ n, (I_n ⊗ C_n ⊗ E_n) →+ M`
    determina de manera única un observable global `F : 𝕌 →+ M` compatible con todas
    las incrustaciones de nivel `embedLevel n`. -/
theorem mru_universal_property {M : Type*} [AddCommMonoid M]
    (f : ∀ n : O, LevelTensor R I C E n →+ M) :
    ∃! F : RelationalUniverse R I C E →+ M,
      ∀ (n : O) (x : LevelTensor R I C E n), F (embedLevel R I C E n x) = f n x := by
  refine ⟨DirectSum.toAddMonoid f, ?_, ?_⟩
  · intro n x
    exact DirectSum.toAddMonoid_of f n x
  · intro G hG
    refine DirectSum.addHom_ext (fun n x => ?_)
    rw [DirectSum.toAddMonoid_of]
    exact hG n x

end MRU

end ECIT
