import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.Analysis.SpecialFunctions.Log.Basic
import ECIT.Triad

/-!
# ECIT — Capa 14: Consistencia Informacional (Axioma 8 · AIC — T39)

Cierra la formalización en Lean 4 de la serie completa de axiomas primarios y
secundarios de `paper/Spanish/ecit_first_paper_es.md` mediante el **Axioma 8
(Consistencia Informacional, AIC)**:

$$\mathfrak{I}_{\text{ICE}} = \log_2 \left(
  \frac{\det(\Sigma_I + \Sigma_C + \Sigma_E)}{(\det \Sigma_I \det \Sigma_C \det \Sigma_E)^{1/3}}
\right)$$

- **Teorema T39a (`aic_amgm_three_cube`) — Desigualdad AM–GM cúbica ICE:**
  Para cualesquiera `a, b, c ≥ 0`, se cumple `27 · a · b · c ≤ (a + b + c)³`.
- **Teorema T39b (`aic_scale_invariant`) — Invariancia de escala del AIC:**
  Bajo reescalamiento homogéneo de determinantes `d ↦ s · d` (`s > 0`),
  la normalización por raíz cúbica garantiza que `𝔗_ICE` es estrictamente
  adimensional e invariante ante cambios de unidades.
- **Teorema T39c (`aic_lower_bound_log2_three`) — Cota inferior sinérgica:**
  Siempre que los determinantes positivos satisfagan la cota de Minkowski–AM–GM
  `3 · (d_I · d_C · d_E)^(1/3) ≤ d_tot`, se cumple
  `log 3 / log 2 ≤ aicInfoConsistency d_tot d_I d_C d_E`.
- **Teorema T39d (`aic_scalar_strictly_positive`) — Positividad incondicional 1D:**
  En dimensión escalar (`d_tot = d_I + d_C + d_E`), combinando `T39a` y `T39c`,
  se demuestra incondicionalmente `0 < aicInfoConsistency (d_I + d_C + d_E) d_I d_C d_E`
  para cualesquiera varianzas positivas `d_I, d_C, d_E > 0`.
-/

namespace ECIT

noncomputable section

/-- Medida de Consistencia Informacional del Axioma 8 (AIC) en bits (`log₂`). -/
def aicInfoConsistency (d_tot d_I d_C d_E : ℝ) : ℝ :=
  Real.log (d_tot / (d_I * d_C * d_E) ^ ((1 : ℝ) / 3)) / Real.log 2

/-! ### Teorema T39a — Desigualdad cúbica AM–GM para la tríada ICE -/

theorem aic_amgm_three_cube {a b c : ℝ}
    (ha : 0 ≤ a) (hb : 0 ≤ b) (hc : 0 ≤ c) :
    27 * a * b * c ≤ (a + b + c) ^ 3 := by
  have hid :
      2 * ((a + b + c) ^ 3 - 27 * a * b * c) =
        (a + b + c) * ((a - b) ^ 2 + (b - c) ^ 2 + (c - a) ^ 2) +
          6 * (a * (b - c) ^ 2 + b * (c - a) ^ 2 + c * (a - b) ^ 2) := by
    ring
  have hsq : 0 ≤ (a - b) ^ 2 + (b - c) ^ 2 + (c - a) ^ 2 := by
    nlinarith [sq_nonneg (a - b), sq_nonneg (b - c), sq_nonneg (c - a)]
  have h1 : 0 ≤ (a + b + c) * ((a - b) ^ 2 + (b - c) ^ 2 + (c - a) ^ 2) :=
    mul_nonneg (by linarith) hsq
  have h2 : 0 ≤ a * (b - c) ^ 2 + b * (c - a) ^ 2 + c * (a - b) ^ 2 := by
    have ha' : 0 ≤ a * (b - c) ^ 2 := mul_nonneg ha (sq_nonneg (b - c))
    have hb' : 0 ≤ b * (c - a) ^ 2 := mul_nonneg hb (sq_nonneg (c - a))
    have hc' : 0 ≤ c * (a - b) ^ 2 := mul_nonneg hc (sq_nonneg (a - b))
    linarith
  linarith

/-! ### Teorema T39b — Invariancia de escala de `𝔗_ICE` bajo raíz cúbica -/

theorem aic_scale_invariant {s d_tot d_I d_C d_E : ℝ}
    (hs : 0 < s) (hI : 0 < d_I) (hC : 0 < d_C) (hE : 0 < d_E) :
    aicInfoConsistency (s * d_tot) (s * d_I) (s * d_C) (s * d_E) =
      aicInfoConsistency d_tot d_I d_C d_E := by
  unfold aicInfoConsistency
  have hprod : 0 < d_I * d_C * d_E := mul_pos (mul_pos hI hC) hE
  have hs3_pos : 0 < s ^ (3 : ℝ) := Real.rpow_pos_of_pos hs 3
  have hs_cube : s ^ (3 : ℝ) = s * s * s := by
    have h3 : (3 : ℝ) = ((3 : ℕ) : ℝ) := by norm_num
    rw [h3, Real.rpow_natCast]
    ring
  have hfactor : (s * d_I) * (s * d_C) * (s * d_E) = s ^ (3 : ℝ) * (d_I * d_C * d_E) := by
    rw [hs_cube]
    ring
  have hdenom :
      ((s * d_I) * (s * d_C) * (s * d_E)) ^ ((1 : ℝ) / 3) =
        s * (d_I * d_C * d_E) ^ ((1 : ℝ) / 3) := by
    rw [hfactor, Real.mul_rpow (le_of_lt hs3_pos) (le_of_lt hprod),
        ← Real.rpow_mul (le_of_lt hs)]
    have hmul1 : (3 : ℝ) * ((1 : ℝ) / 3) = 1 := by norm_num
    rw [hmul1, Real.rpow_one]
  rw [hdenom, mul_div_mul_left d_tot ((d_I * d_C * d_E) ^ ((1 : ℝ) / 3)) (ne_of_gt hs)]

/-! ### Teorema T39c — Cota inferior sinérgica `log₂(3)` bajo Minkowski–AM–GM -/

theorem aic_lower_bound_log2_three {d_tot d_I d_C d_E : ℝ}
    (hI : 0 < d_I) (hC : 0 < d_C) (hE : 0 < d_E)
    (hmink : 3 * (d_I * d_C * d_E) ^ ((1 : ℝ) / 3) ≤ d_tot) :
    Real.log 3 / Real.log 2 ≤ aicInfoConsistency d_tot d_I d_C d_E := by
  unfold aicInfoConsistency
  have hprod : 0 < d_I * d_C * d_E := mul_pos (mul_pos hI hC) hE
  have hg : 0 < (d_I * d_C * d_E) ^ ((1 : ℝ) / 3) := Real.rpow_pos_of_pos hprod _
  have hratio : (3 : ℝ) ≤ d_tot / (d_I * d_C * d_E) ^ ((1 : ℝ) / 3) :=
    (le_div_iff₀ hg).mpr hmink
  have hlog : Real.log 3 ≤ Real.log (d_tot / (d_I * d_C * d_E) ^ ((1 : ℝ) / 3)) :=
    Real.log_le_log (by norm_num) hratio
  have hlog2 : 0 < Real.log 2 := Real.log_pos (by norm_num)
  exact div_le_div_of_nonneg_right hlog (le_of_lt hlog2)

/-! ### Teorema T39d — Positividad incondicional de `𝔗_ICE` en dimensión escalar -/

theorem aic_scalar_strictly_positive {d_I d_C d_E : ℝ}
    (hI : 0 < d_I) (hC : 0 < d_C) (hE : 0 < d_E) :
    0 < aicInfoConsistency (d_I + d_C + d_E) d_I d_C d_E := by
  have hprod : 0 < d_I * d_C * d_E := mul_pos (mul_pos hI hC) hE
  set g : ℝ := (d_I * d_C * d_E) ^ ((1 : ℝ) / 3)
  have hg : 0 < g := Real.rpow_pos_of_pos hprod _
  have hg3 : g ^ 3 = d_I * d_C * d_E := by
    have h3 : (3 : ℝ) = ((3 : ℕ) : ℝ) := by norm_num
    rw [← Real.rpow_natCast g 3, ← h3]
    dsimp only [g]
    rw [← Real.rpow_mul (le_of_lt hprod)]
    have hmul1 : ((1 : ℝ) / 3) * 3 = 1 := by norm_num
    rw [hmul1, Real.rpow_one]
  have h3g3 : (3 * g) ^ 3 = 27 * d_I * d_C * d_E := by
    calc (3 * g) ^ 3 = 27 * g ^ 3 := by ring
      _ = 27 * (d_I * d_C * d_E) := by rw [hg3]
      _ = 27 * d_I * d_C * d_E := by ring
  have hcube : (3 * g) ^ 3 ≤ (d_I + d_C + d_E) ^ 3 := by
    rw [h3g3]
    exact aic_amgm_three_cube (le_of_lt hI) (le_of_lt hC) (le_of_lt hE)
  have hmink : 3 * g ≤ d_I + d_C + d_E := by
    by_contra hgt
    push_neg at hgt
    have hpos : 0 < (3 * g) ^ 2 + (3 * g) * (d_I + d_C + d_E) + (d_I + d_C + d_E) ^ 2 := by
      nlinarith
    have hdiff : (3 * g) ^ 3 - (d_I + d_C + d_E) ^ 3 =
        (3 * g - (d_I + d_C + d_E)) *
          ((3 * g) ^ 2 + (3 * g) * (d_I + d_C + d_E) + (d_I + d_C + d_E) ^ 2) := by
      ring
    have hstrict : 0 < (3 * g) ^ 3 - (d_I + d_C + d_E) ^ 3 := by
      rw [hdiff]
      exact mul_pos (by linarith) hpos
    linarith
  have hbound : Real.log 3 / Real.log 2 ≤ aicInfoConsistency (d_I + d_C + d_E) d_I d_C d_E :=
    aic_lower_bound_log2_three hI hC hE hmink
  have hlog3 : 0 < Real.log 3 := Real.log_pos (by norm_num)
  have hlog2 : 0 < Real.log 2 := Real.log_pos (by norm_num)
  exact lt_of_lt_of_le (div_pos hlog3 hlog2) hbound

end

end ECIT
