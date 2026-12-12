import Mathlib.MeasureTheory.Integral.IntervalIntegral

/-!
# ECIT — Capa 4A: Funcional Completo de Persistencia Contextual ℛ(t)

Formalización del funcional de tres términos definido en `paper/English/ecit_first_paper_en.md`
(Sec. 3 y Sec. 7) y `theory/teea/teea.md` (Sec. 3):

  ℛ(t) = α ‖δI/δC‖² + β S(C|I) + γ ∫_{t₀}^{t} (E_obs(s) - E_ICE(s))² ds

Resultados principales:
- Teorema T7a (`persistence_nonneg`): no-negatividad de `ℛ(t)` bajo parámetros `α, β, γ ≥ 0`.
- Teorema T7b (`persistence_zero_ideal`): en el estado ideal (rigidez nula, entropía nula y
  ajuste emergente exacto `E_obs = E_ICE`), el funcional se anula (`ℛ(t) = 0`, caracterizando `ICE(0)`).
- Teorema T8 (`persistence_mono_time`): manteniendo fijas la rigidez y la entropía, el error
  emergente acumulado hace que `ℛ(t)` sea monótono no decreciente en el tiempo (`t₁ ≤ t₂ → ℛ(t₁) ≤ ℛ(t₂)`).
-/

namespace ECIT

noncomputable section

open MeasureTheory intervalIntegral

/-- Pesos no negativos `(α, β, γ)` del funcional de persistencia contextual `ℛ(t)`. -/
structure PersistenceWeights where
  α : ℝ
  β : ℝ
  γ : ℝ
  hα : 0 ≤ α
  hβ : 0 ≤ β
  hγ : 0 ≤ γ

/-- Funcional de persistencia contextual `ℛ(t)` para rigidez `rig`, entropía condicional `ent`
    y trayectorias emergentes observada `eObs` y predicha `eIce` sobre `[t₀, t]`. -/
def persistenceFunctional (w : PersistenceWeights)
    (rig ent : ℝ) (eObs eIce : ℝ → ℝ) (t₀ t : ℝ) : ℝ :=
  w.α * rig ^ 2 + w.β * ent + w.γ * ∫ s in t₀..t, (eObs s - eIce s) ^ 2

/-! ### Teorema T7a — No-negatividad de `ℛ(t)` -/

theorem persistence_nonneg (w : PersistenceWeights)
    {rig ent t₀ t : ℝ} (hent : 0 ≤ ent) (ht : t₀ ≤ t)
    (eObs eIce : ℝ → ℝ) :
    0 ≤ persistenceFunctional w rig ent eObs eIce t₀ t := by
  unfold persistenceFunctional
  have h1 : 0 ≤ w.α * rig ^ 2 := mul_nonneg w.hα (sq_nonneg rig)
  have h2 : 0 ≤ w.β * ent := mul_nonneg w.hβ hent
  have hint : 0 ≤ ∫ s in t₀..t, (eObs s - eIce s) ^ 2 :=
    intervalIntegral.integral_nonneg ht (fun s _ => sq_nonneg (eObs s - eIce s))
  have h3 : 0 ≤ w.γ * ∫ s in t₀..t, (eObs s - eIce s) ^ 2 := mul_nonneg w.hγ hint
  linarith

/-! ### Teorema T7b — Caracterización del estado ideal `ICE(0)` (`ℛ(t) = 0`) -/

theorem persistence_zero_ideal (w : PersistenceWeights)
    {eObs eIce : ℝ → ℝ} (heq : ∀ s, eObs s = eIce s) (t₀ t : ℝ) :
    persistenceFunctional w 0 0 eObs eIce t₀ t = 0 := by
  unfold persistenceFunctional
  have hsub : (fun s => (eObs s - eIce s) ^ 2) = fun _ => (0 : ℝ) := by
    funext s
    simp [heq s]
  rw [hsub]
  simp

/-! ### Teorema T8 — Monotonicidad temporal del error emergente acumulado -/

theorem persistence_mono_time (w : PersistenceWeights)
    (rig ent : ℝ) {eObs eIce : ℝ → ℝ}
    (hcObs : Continuous eObs) (hcIce : Continuous eIce)
    {t₀ t₁ t₂ : ℝ} (h12 : t₁ ≤ t₂) :
    persistenceFunctional w rig ent eObs eIce t₀ t₁ ≤
      persistenceFunctional w rig ent eObs eIce t₀ t₂ := by
  unfold persistenceFunctional
  have hcSq : Continuous (fun s => (eObs s - eIce s) ^ 2) := (hcObs.sub hcIce).pow 2
  have hint1 := hcSq.intervalIntegrable (μ := volume) t₀ t₁
  have hint2 := hcSq.intervalIntegrable (μ := volume) t₁ t₂
  have hadd := integral_add_adjacent_intervals hint1 hint2
  have htail : 0 ≤ ∫ s in t₁..t₂, (eObs s - eIce s) ^ 2 :=
    intervalIntegral.integral_nonneg h12 (fun s _ => sq_nonneg (eObs s - eIce s))
  have hmul : 0 ≤ w.γ * ∫ s in t₁..t₂, (eObs s - eIce s) ^ 2 := mul_nonneg w.hγ htail
  rw [← hadd, mul_add]
  linarith

end

end ECIT
