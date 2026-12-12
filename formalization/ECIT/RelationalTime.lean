import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.MeasureTheory.Integral.IntervalIntegral

/-!
# ECIT — Capa 2: Tiempo Propio Relacional τ(t)

Formalización de la definición de tiempo relacional de `paper/English/ecit_first_paper_en.md` (Sec. 9)
y `theory/fuerza_energia_campo/fuerza_energia_campo.md` (Sec. 2):

  τ(t) = ∫₀ᵗ 1 / √(1 + ‖∇_I E(t')‖²) dt'

Resultados principales:
- Cotas puntuales de la tasa temporal: `0 < timeRate ≤ 1` y caracterización de igualdad.
- Teorema T1: monotonicidad estricta de `τ(t)` para tasa continua.
- Teorema T2: cota de dilatación relacional `0 ≤ τ(t) ≤ t` para todo `t ≥ 0`.
- Caso límite clásico: si `‖∇_I E‖ ≡ 0`, entonces `τ(t) = t`.
-/

namespace ECIT

open MeasureTheory intervalIntegral

/-- Tasa instantánea de tiempo relacional: `1 / √(1 + g(t)²)` donde `g(t) = ‖∇_I E(t)‖`. -/
noncomputable def timeRate (gradNorm : ℝ → ℝ) (t : ℝ) : ℝ :=
  1 / Real.sqrt (1 + (gradNorm t) ^ 2)

/-- Tiempo propio relacional acumulado en el intervalo `[0, t]`. -/
noncomputable def relationalTime (gradNorm : ℝ → ℝ) (t : ℝ) : ℝ :=
  ∫ s in (0 : ℝ)..t, timeRate gradNorm s

lemma one_le_sqrt_one_add_sq (x : ℝ) : (1 : ℝ) ≤ Real.sqrt (1 + x ^ 2) := by
  have h1 : (1 : ℝ) ≤ 1 + x ^ 2 := by nlinarith [sq_nonneg x]
  calc
    (1 : ℝ) = Real.sqrt 1 := by simp
    _ ≤ Real.sqrt (1 + x ^ 2) := Real.sqrt_le_sqrt h1

lemma sqrt_one_add_sq_pos (x : ℝ) : 0 < Real.sqrt (1 + x ^ 2) := by
  have h := one_le_sqrt_one_add_sq x
  linarith

/-- La tasa de tiempo relacional es estrictamente positiva en todo instante. -/
theorem timeRate_pos (gradNorm : ℝ → ℝ) (t : ℝ) :
    0 < timeRate gradNorm t := by
  unfold timeRate
  exact div_pos zero_lt_one (sqrt_one_add_sq_pos (gradNorm t))

/-- La tasa de tiempo relacional nunca supera 1 (dilatación temporal). -/
theorem timeRate_le_one (gradNorm : ℝ → ℝ) (t : ℝ) :
    timeRate gradNorm t ≤ 1 := by
  unfold timeRate
  rw [div_le_one (sqrt_one_add_sq_pos (gradNorm t))]
  exact one_le_sqrt_one_add_sq (gradNorm t)

/-- La tasa vale 1 si y solo si el gradiente emergente se anula. -/
theorem timeRate_eq_one_iff (gradNorm : ℝ → ℝ) (t : ℝ) :
    timeRate gradNorm t = 1 ↔ gradNorm t = 0 := by
  unfold timeRate
  have hpos : 0 < Real.sqrt (1 + (gradNorm t) ^ 2) := sqrt_one_add_sq_pos (gradNorm t)
  rw [div_eq_one_iff_eq (ne_of_gt hpos)]
  constructor
  · intro h
    have hsq : 1 + (gradNorm t) ^ 2 = 1 := by
      have := congrArg (fun u => u ^ 2) h
      have hnn : 0 ≤ 1 + (gradNorm t) ^ 2 := by nlinarith [sq_nonneg (gradNorm t)]
      simpa [Real.sq_sqrt hnn] using this.symm
    have hzero : (gradNorm t) ^ 2 = 0 := by linarith
    exact sq_eq_zero_iff.mp hzero
  · intro h
    simp [h]

/-- Si `gradNorm` es continua, también lo es `timeRate gradNorm`. -/
lemma continuous_timeRate {gradNorm : ℝ → ℝ} (hcont : Continuous gradNorm) :
    Continuous (timeRate gradNorm) := by
  unfold timeRate
  refine continuous_const.div ?_ (fun t => ne_of_gt (sqrt_one_add_sq_pos (gradNorm t)))
  exact Real.continuous_sqrt.comp (continuous_const.add (hcont.pow 2))

/-! ### Teorema T1 — Monotonicidad estricta de `τ(t)` -/

theorem relationalTime_strictMono {gradNorm : ℝ → ℝ} (hcont : Continuous gradNorm) :
    StrictMono (relationalTime gradNorm) := by
  intro t₁ t₂ hlt
  have hc : Continuous (timeRate gradNorm) := continuous_timeRate hcont
  have hdiff : relationalTime gradNorm t₂ - relationalTime gradNorm t₁ =
      ∫ s in t₁..t₂, timeRate gradNorm s := by
    unfold relationalTime
    have hint1 := hc.intervalIntegrable (μ := volume) 0 t₁
    have hint2 := hc.intervalIntegrable (μ := volume) t₁ t₂
    have hadd := integral_add_adjacent_intervals hint1 hint2
    linarith
  have hpos : 0 < ∫ s in t₁..t₂, timeRate gradNorm s := by
    exact intervalIntegral.integral_pos hlt hc.continuousOn
      (fun s _ => le_of_lt (timeRate_pos gradNorm s))
      ⟨t₁, Set.left_mem_Icc.mpr (le_of_lt hlt), timeRate_pos gradNorm t₁⟩
  linarith

/-! ### Teorema T2 — Cota de dilatación relacional `0 ≤ τ(t) ≤ t` -/

theorem relationalTime_bounds {gradNorm : ℝ → ℝ} (hcont : Continuous gradNorm)
    {t : ℝ} (ht : 0 ≤ t) :
    0 ≤ relationalTime gradNorm t ∧ relationalTime gradNorm t ≤ t := by
  have hc : Continuous (timeRate gradNorm) := continuous_timeRate hcont
  constructor
  · unfold relationalTime
    exact intervalIntegral.integral_nonneg ht (fun s _ => le_of_lt (timeRate_pos gradNorm s))
  · unfold relationalTime
    have hle := intervalIntegral.integral_mono_on ht
      (hc.intervalIntegrable (μ := volume) 0 t)
      (continuous_const.intervalIntegrable (μ := volume) 0 t)
      (fun s _ => timeRate_le_one gradNorm s)
    simpa using hle

/-- Caso límite clásico: en ausencia de gradiente emergente (`‖∇_I E‖ ≡ 0`),
    el tiempo relacional coincide exactamente con el tiempo reloj `t`. -/
theorem relationalTime_eq_clock_of_zero {gradNorm : ℝ → ℝ}
    (hzero : ∀ s, gradNorm s = 0) (t : ℝ) :
    relationalTime gradNorm t = t := by
  unfold relationalTime timeRate
  simp [hzero]

end ECIT
