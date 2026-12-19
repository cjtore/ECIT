import Mathlib.Analysis.SpecialFunctions.Log.Basic
import ECIT.PCP

/-!
# ECIT — Capa 13: Formalización de Axiomas Secundarios (AAS y ETA — T37–T38)

Formaliza en Lean 4 los dos primeros Axiomas Secundarios de
`paper/Spanish/ecit_first_paper_es.md` (Axioma 6: Autoorganización Adaptativa
AAS, y Axioma 7: Termodinámica Extendida ETA):

- **Teorema T37a (`aas_logistic_equilibria`) — AAS (Axioma 6):**
  Para tasa `α > 0` y capacidad de carga contextual `K > 0`, el término logístico
  `α · I · (1 - I / K)` se anula si y solo si `I = 0` o `I = K`.
- **Teorema T37b (`aas_logistic_positive_interior`) — AAS (Axioma 6):**
  En el interior `0 < I < K`, la tasa logística es estrictamente positiva,
  impulsando la invariancia hacia la capacidad de carga contextual `K(C)`.
- **Teorema T37c (`aas_logistic_restoring_above_K`) — AAS (Axioma 6):**
  Por encima de la capacidad de carga (`I > K`), la tasa logística es
  estrictamente negativa, restaurando el sistema hacia `K(C)`.
- **Teorema T37d (`aas_upper_boundary_invariant`) — AAS (Axioma 6):**
  En la frontera superior `I = K`, ante un flujo adaptativo con divergencia no
  negativa (`β ≥ 0`, `divFlux ≥ 0`), la tasa total satisface `∂_t I ≤ 0`,
  preservando el intervalo invariante `[0, K(C)]`.
- **Teorema T38a (`eta_classical_thermodynamic_limit`) — ETA (Axioma 7):**
  Cuando todos los parámetros de orden emergente permanecen estacionarios
  (`dΛ_k = 0`), el balance entrópico extendido se reduce exactamente al límite
  clásico `d𝔖 = δℛ / T + μ · d𝒩`.
- **Teorema T38b (`eta_pcp_order_creation_bound`) — ETA (Axioma 7):**
  Acoplamiento ETA–PCP: en un sistema cerrado (`d𝒩 = 0`) a temperatura `T > 0`
  bajo disipación PCP (`δℛ ≤ 0`) y producción neta no negativa de orden emergente
  (`∑ θ_k dΛ_k ≥ 0`), el cambio entrópico satisface `d𝔖 ≤ 0`.
- **Teorema T38c (`eta_relational_energy_identity`) — ETA (Axioma 7):**
  Para toda temperatura `T > 0`, el balance ETA equivale exactamente a la forma
  de primera ley `T · d𝔖 = δℛ + T · (μ · d𝒩) - T · ∑ θ_k dΛ_k`.
-/

namespace ECIT

open scoped BigOperators

noncomputable section

/-! ### Axioma 6 (AAS) — T37a–T37d: Dinámica logística adaptativa e invarianza de `[0, K(C)]` -/

/-- Término de crecimiento/decaimiento logístico del Axioma 6 (AAS). -/
def aasLogisticRate (α K I : ℝ) : ℝ := α * I * (1 - I / K)

/-- Tasa completa de evolución de invariancias AAS (`∂_t I = α I (1 - I/K) - β divFlux`). -/
def aasEvolutionRate (α K β I divFlux : ℝ) : ℝ :=
  aasLogisticRate α K I - β * divFlux

theorem aas_logistic_equilibria {α K I : ℝ} (hα : 0 < α) (hK : 0 < K) :
    aasLogisticRate α K I = 0 ↔ I = 0 ∨ I = K := by
  unfold aasLogisticRate
  have hα0 : α ≠ 0 := ne_of_gt hα
  have hK0 : K ≠ 0 := ne_of_gt hK
  constructor
  · intro h
    rcases mul_eq_zero.mp h with h1 | h2
    · rcases mul_eq_zero.mp h1 with hαz | hIz
      · exact absurd hαz hα0
      · exact Or.inl hIz
    · right
      have hdiv : I / K = 1 := by linarith
      exact (div_eq_one_iff_eq hK0).mp hdiv
  · intro h
    rcases h with rfl | rfl
    · simp
    · rw [div_self hK0, sub_self, mul_zero]

theorem aas_logistic_positive_interior {α K I : ℝ}
    (hα : 0 < α) (hK : 0 < K) (hI0 : 0 < I) (hIK : I < K) :
    0 < aasLogisticRate α K I := by
  unfold aasLogisticRate
  have hdiv : I / K < 1 := (div_lt_one hK).mpr hIK
  have hfac : 0 < 1 - I / K := by linarith
  exact mul_pos (mul_pos hα hI0) hfac

theorem aas_logistic_restoring_above_K {α K I : ℝ}
    (hα : 0 < α) (hK : 0 < K) (hKI : K < I) :
    aasLogisticRate α K I < 0 := by
  unfold aasLogisticRate
  have hI0 : 0 < I := lt_trans hK hKI
  have hdiv : 1 < I / K := (one_lt_div hK).mpr hKI
  have hfac : 1 - I / K < 0 := by linarith
  exact mul_neg_of_pos_of_neg (mul_pos hα hI0) hfac

theorem aas_upper_boundary_invariant {α K β divFlux : ℝ}
    (hK : 0 < K) (hβ : 0 ≤ β) (hdiv : 0 ≤ divFlux) :
    aasEvolutionRate α K β K divFlux ≤ 0 := by
  unfold aasEvolutionRate aasLogisticRate
  rw [div_self (ne_of_gt hK), sub_self, mul_zero, zero_sub]
  have hmul : 0 ≤ β * divFlux := mul_nonneg hβ hdiv
  linarith

/-! ### Axioma 7 (ETA) — T38a–T38c: Balance entrópico extendido, límite clásico y PCP -/

/-- Balance entrópico extendido del Axioma 7 (ETA) truncado a `M` parámetros de orden emergente. -/
def etaEntropyBalance (δR T μ dN : ℝ) (θ dΛ : ℕ → ℝ) (M : ℕ) : ℝ :=
  δR / T + μ * dN - ∑ k ∈ Finset.range M, θ k * dΛ k

theorem eta_classical_thermodynamic_limit {δR T μ dN : ℝ} {θ dΛ : ℕ → ℝ} {M : ℕ}
    (hclassical : ∀ k ∈ Finset.range M, dΛ k = 0) :
    etaEntropyBalance δR T μ dN θ dΛ M = δR / T + μ * dN := by
  unfold etaEntropyBalance
  have hzero : ∑ k ∈ Finset.range M, θ k * dΛ k = 0 := by
    refine Finset.sum_eq_zero fun k hk => ?_
    rw [hclassical k hk, mul_zero]
  rw [hzero, sub_zero]

theorem eta_pcp_order_creation_bound {δR T μ : ℝ} {θ dΛ : ℕ → ℝ} {M : ℕ}
    (hT : 0 < T) (hpcp : δR ≤ 0)
    (horder : 0 ≤ ∑ k ∈ Finset.range M, θ k * dΛ k) :
    etaEntropyBalance δR T μ 0 θ dΛ M ≤ 0 := by
  unfold etaEntropyBalance
  rw [mul_zero, add_zero]
  have hneg : 0 ≤ -δR / T := div_nonneg (by linarith) (le_of_lt hT)
  have hrel : δR / T ≤ 0 := by
    rw [neg_div] at hneg
    linarith
  linarith

theorem eta_relational_energy_identity {δR T μ dN : ℝ} {θ dΛ : ℕ → ℝ} {M : ℕ}
    (hT : 0 < T) :
    T * etaEntropyBalance δR T μ dN θ dΛ M =
      δR + T * (μ * dN) - T * ∑ k ∈ Finset.range M, θ k * dΛ k := by
  unfold etaEntropyBalance
  have hT0 : T ≠ 0 := ne_of_gt hT
  field_simp [hT0] <;> ring

end

end ECIT
