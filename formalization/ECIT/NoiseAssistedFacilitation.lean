import Mathlib.Data.Real.Sqrt
import Mathlib.Tactic

/-!
# ECIT — Capa 16: Facilitación No-Monotónica Asistida por Ruido (AX:NAF / T44–T50)

Formalización en Lean 4 del mecanismo unificado `MECH-CAND-001` → `AX:NAF`
(Facilitación No-Monotónica Asistida por Ruido / Ventana Contextual Óptima),
que explica conjuntamente el transporte cuántico asistido por entorno (`exp16`,
QBP ENAQT) y la resonancia estocástica neuronal (`exp22`, NEU FitzHugh–Nagumo).

Bajo una barrera subumbral o estado oscuro coherente, el perfil de desempeño
funcional en función de la tasa de ruido contextual `γ ≥ 0` adopta la forma
unimodal racional no-tautológica:
`η(γ) = η₀ + (a · γ) / (b + c · γ + d · γ²)` con `a, b, d > 0` y `c ≥ 0`,
mientras que en el régimen supraumbral o sin estado oscuro (ablación negativa
de `exp22` y cadena 1D de `exp16`) el ruido actúa de forma puramente erosiva:
`η_supra(γ) = η₀ / (1 + α · γ)` con `η₀, α > 0`.

Resultados principales:
- **T44 (`naf_zero_noise_baseline`)**: línea base sin ruido `η(0) = η₀`.
- **T45 (`naf_strict_gain_positive_noise`)**: ganancia estricta `η(γ) > η₀` para todo `γ > 0`.
- **T46 (`naf_unique_optimum_at_sqrt`)**: máximo global único en `γ* = √(b / d) > 0`.
- **T47a (`naf_strictly_increasing_below_opt`)**: crecimiento estricto en `[0, γ*]`
  (escape de bloqueo / ruptura de estado oscuro).
- **T47b (`naf_strictly_decreasing_above_opt`)**: decaimiento estricto en `[γ*, ∞)`
  (régimen Zeno / sobreamortiguado).
- **T48 (`naf_zeno_asymptotic_collapse`)**: colapso asintótico de Zeno `η(γ) → η₀` cuando `γ → ∞`.
- **T49 (`naf_contextual_window_exists`)**: existencia de ventana contextual acotada
  `0 < γ_min < γ* < γ_max` para cualquier umbral `η₀ < η_req < η(γ*)`.
- **T50 (`naf_suprathreshold_monotone_degradation`)**: degradación estrictamente monótona
  en ausencia de barrera subumbral / estado oscuro.
-/

namespace ECIT

noncomputable section

/-- Parámetros físicos explícitos del perfil unimodal racional de Facilitación
    Asistida por Ruido (`AX:NAF`). Todas las hipótesis de régimen son explícitas. -/
structure NAFParams where
  η₀ : ℝ
  a : ℝ
  b : ℝ
  c : ℝ
  d : ℝ
  ha : 0 < a
  hb : 0 < b
  hc : 0 ≤ c
  hd : 0 < d

/-- Perfil de eficiencia/desempeño asistido por ruido contextual `γ ≥ 0`:
    `η(γ) = η₀ + (a · γ) / (b + c · γ + d · γ²)`. -/
def nafEfficiency (p : NAFParams) (γ : ℝ) : ℝ :=
  p.η₀ + (p.a * γ) / (p.b + p.c * γ + p.d * γ ^ 2)

/-- Tasa óptima única de ruido contextual `γ* = √(b / d)`. -/
def nafOptimalNoise (p : NAFParams) : ℝ :=
  Real.sqrt (p.b / p.d)

/-- Régimen puramente erosivo sin barrera subumbral / sin estado oscuro:
    `η_supra(γ) = η₀ / (1 + α · γ)`. -/
def nafSuprathreshold (η₀ α γ : ℝ) : ℝ :=
  η₀ / (1 + α * γ)

/-! ### Lemas auxiliares algebraicos -/

lemma naf_denom_pos (p : NAFParams) {γ : ℝ} (hγ : 0 ≤ γ) :
    0 < p.b + p.c * γ + p.d * γ ^ 2 := by
  have h1 : 0 ≤ p.c * γ := mul_nonneg p.hc hγ
  have h2 : 0 ≤ p.d * γ ^ 2 := mul_nonneg (le_of_lt p.hd) (sq_nonneg γ)
  linarith [p.hb]

lemma nafOptimalNoise_pos (p : NAFParams) : 0 < nafOptimalNoise p := by
  unfold nafOptimalNoise
  exact Real.sqrt_pos.mpr (div_pos p.hb p.hd)

lemma nafOptimalNoise_sq (p : NAFParams) : (nafOptimalNoise p) ^ 2 = p.b / p.d := by
  unfold nafOptimalNoise
  exact Real.sq_sqrt (le_of_lt (div_pos p.hb p.hd))

lemma naf_diff_formula (p : NAFParams) {γ₁ γ₂ : ℝ} (hγ₁ : 0 ≤ γ₁) (hγ₂ : 0 ≤ γ₂) :
    nafEfficiency p γ₂ - nafEfficiency p γ₁ =
      (p.a * (γ₂ - γ₁) * (p.b - p.d * γ₁ * γ₂)) /
        ((p.b + p.c * γ₂ + p.d * γ₂ ^ 2) * (p.b + p.c * γ₁ + p.d * γ₁ ^ 2)) := by
  unfold nafEfficiency
  have hd₁ : p.b + p.c * γ₁ + p.d * γ₁ ^ 2 ≠ 0 := ne_of_gt (naf_denom_pos p hγ₁)
  have hd₂ : p.b + p.c * γ₂ + p.d * γ₂ ^ 2 ≠ 0 := ne_of_gt (naf_denom_pos p hγ₂)
  field_simp [hd₁, hd₂]
  ring

lemma naf_opt_gap_formula (p : NAFParams) {γ : ℝ} (hγ : 0 ≤ γ) :
    nafEfficiency p (nafOptimalNoise p) - nafEfficiency p γ =
      (p.a * p.d * nafOptimalNoise p * (γ - nafOptimalNoise p) ^ 2) /
        ((p.b + p.c * nafOptimalNoise p + p.d * (nafOptimalNoise p) ^ 2) *
          (p.b + p.c * γ + p.d * γ ^ 2)) := by
  have hopt_pos : 0 < nafOptimalNoise p := nafOptimalNoise_pos p
  rw [naf_diff_formula p hγ (le_of_lt hopt_pos)]
  have hb_eq : p.b = p.d * (nafOptimalNoise p) ^ 2 := by
    rw [nafOptimalNoise_sq p]
    field_simp [ne_of_gt p.hd]
  congr 1
  rw [hb_eq]
  ring

/-! ### Teoremas principales de la Capa 16 (T44–T50) -/

/-- **Teorema T44 (`naf_zero_noise_baseline`):**
    En ausencia de ruido (`γ = 0`), la eficiencia coincide con la línea base `η₀`. -/
theorem naf_zero_noise_baseline (p : NAFParams) :
    nafEfficiency p 0 = p.η₀ := by
  unfold nafEfficiency
  simp

/-- **Teorema T45 (`naf_strict_gain_positive_noise`):**
    Para todo nivel de ruido estrictamente positivo `γ > 0`, el mecanismo produce
    una ganancia estricta sobre la línea base: `η(γ) > η₀`. -/
theorem naf_strict_gain_positive_noise (p : NAFParams) {γ : ℝ} (hγ : 0 < γ) :
    p.η₀ < nafEfficiency p γ := by
  unfold nafEfficiency
  have hnum : 0 < p.a * γ := mul_pos p.ha hγ
  have hden : 0 < p.b + p.c * γ + p.d * γ ^ 2 := naf_denom_pos p (le_of_lt hγ)
  linarith [div_pos hnum hden]

/-- **Teorema T46 (`naf_unique_optimum_at_sqrt`):**
    El perfil `η(γ)` alcanza un máximo global único en `γ* = √(b / d) > 0`:
    `η(γ) ≤ η(γ*)` para todo `γ ≥ 0`, con desigualdad estricta `η(γ) < η(γ*)`
    siempre que `γ ≠ γ*`. -/
theorem naf_unique_optimum_at_sqrt (p : NAFParams) :
    0 < nafOptimalNoise p ∧
      (∀ γ, 0 ≤ γ → nafEfficiency p γ ≤ nafEfficiency p (nafOptimalNoise p)) ∧
      (∀ γ, 0 ≤ γ → γ ≠ nafOptimalNoise p →
        nafEfficiency p γ < nafEfficiency p (nafOptimalNoise p)) := by
  have hopt_pos : 0 < nafOptimalNoise p := nafOptimalNoise_pos p
  have hden_opt : 0 < p.b + p.c * nafOptimalNoise p + p.d * (nafOptimalNoise p) ^ 2 :=
    naf_denom_pos p (le_of_lt hopt_pos)
  refine ⟨hopt_pos, ?_, ?_⟩
  · intro γ hγ
    have hgap := naf_opt_gap_formula p hγ
    have hnum : 0 ≤ p.a * p.d * nafOptimalNoise p * (γ - nafOptimalNoise p) ^ 2 :=
      mul_nonneg (le_of_lt (mul_pos (mul_pos p.ha p.hd) hopt_pos)) (sq_nonneg _)
    have hden : 0 < (p.b + p.c * nafOptimalNoise p + p.d * (nafOptimalNoise p) ^ 2) *
        (p.b + p.c * γ + p.d * γ ^ 2) := mul_pos hden_opt (naf_denom_pos p hγ)
    have hnonneg : 0 ≤ nafEfficiency p (nafOptimalNoise p) - nafEfficiency p γ := by
      rw [hgap]
      exact div_nonneg hnum (le_of_lt hden)
    linarith
  · intro γ hγ hne
    have hgap := naf_opt_gap_formula p hγ
    have hsq_pos : 0 < (γ - nafOptimalNoise p) ^ 2 := sq_pos_of_ne_zero (sub_ne_zero.mpr hne)
    have hnum : 0 < p.a * p.d * nafOptimalNoise p * (γ - nafOptimalNoise p) ^ 2 :=
      mul_pos (mul_pos (mul_pos p.ha p.hd) hopt_pos) hsq_pos
    have hden : 0 < (p.b + p.c * nafOptimalNoise p + p.d * (nafOptimalNoise p) ^ 2) *
        (p.b + p.c * γ + p.d * γ ^ 2) := mul_pos hden_opt (naf_denom_pos p hγ)
    have hpos : 0 < nafEfficiency p (nafOptimalNoise p) - nafEfficiency p γ := by
      rw [hgap]
      exact div_pos hnum hden
    linarith

/-- **Teorema T47a (`naf_strictly_increasing_below_opt`):**
    En el régimen subóptimo `[0, γ*]` (escape de bloqueo / ruptura de estado oscuro),
    la eficiencia crece estrictamente con el ruido. -/
theorem naf_strictly_increasing_below_opt (p : NAFParams) {γ₁ γ₂ : ℝ}
    (hγ₁ : 0 ≤ γ₁) (h12 : γ₁ < γ₂) (hγ₂ : γ₂ ≤ nafOptimalNoise p) :
    nafEfficiency p γ₁ < nafEfficiency p γ₂ := by
  have hγ₂_nonneg : 0 ≤ γ₂ := le_trans hγ₁ (le_of_lt h12)
  have hopt_pos : 0 < nafOptimalNoise p := nafOptimalNoise_pos p
  have hb_eq : p.b = p.d * (nafOptimalNoise p) ^ 2 := by
    rw [nafOptimalNoise_sq p]
    field_simp [ne_of_gt p.hd]
  have hprod : γ₁ * γ₂ < (nafOptimalNoise p) ^ 2 := by
    nlinarith
  have hfac : 0 < p.b - p.d * γ₁ * γ₂ := by
    rw [hb_eq]
    nlinarith [p.hd]
  have hdiff := naf_diff_formula p hγ₁ hγ₂_nonneg
  have hnum : 0 < p.a * (γ₂ - γ₁) * (p.b - p.d * γ₁ * γ₂) :=
    mul_pos (mul_pos p.ha (sub_pos.mpr h12)) hfac
  have hden : 0 < (p.b + p.c * γ₂ + p.d * γ₂ ^ 2) * (p.b + p.c * γ₁ + p.d * γ₁ ^ 2) :=
    mul_pos (naf_denom_pos p hγ₂_nonneg) (naf_denom_pos p hγ₁)
  have hpos : 0 < nafEfficiency p γ₂ - nafEfficiency p γ₁ := by
    rw [hdiff]
    exact div_pos hnum hden
  linarith

/-- **Teorema T47b (`naf_strictly_decreasing_above_opt`):**
    En el régimen sobreóptimo `[γ*, ∞)` (régimen Zeno / sobreamortiguado),
    la eficiencia decae estrictamente al aumentar el ruido. -/
theorem naf_strictly_decreasing_above_opt (p : NAFParams) {γ₁ γ₂ : ℝ}
    (hγ₁ : nafOptimalNoise p ≤ γ₁) (h12 : γ₁ < γ₂) :
    nafEfficiency p γ₂ < nafEfficiency p γ₁ := by
  have hopt_pos : 0 < nafOptimalNoise p := nafOptimalNoise_pos p
  have hγ₁_nonneg : 0 ≤ γ₁ := le_trans (le_of_lt hopt_pos) hγ₁
  have hγ₂_nonneg : 0 ≤ γ₂ := le_trans hγ₁_nonneg (le_of_lt h12)
  have hb_eq : p.b = p.d * (nafOptimalNoise p) ^ 2 := by
    rw [nafOptimalNoise_sq p]
    field_simp [ne_of_gt p.hd]
  have hprod : (nafOptimalNoise p) ^ 2 < γ₁ * γ₂ := by
    nlinarith
  have hfac : p.b - p.d * γ₁ * γ₂ < 0 := by
    rw [hb_eq]
    nlinarith [p.hd]
  have hdiff := naf_diff_formula p hγ₁_nonneg hγ₂_nonneg
  have hnum : p.a * (γ₂ - γ₁) * (p.b - p.d * γ₁ * γ₂) < 0 :=
    mul_neg_of_pos_of_neg (mul_pos p.ha (sub_pos.mpr h12)) hfac
  have hden : 0 < (p.b + p.c * γ₂ + p.d * γ₂ ^ 2) * (p.b + p.c * γ₁ + p.d * γ₁ ^ 2) :=
    mul_pos (naf_denom_pos p hγ₂_nonneg) (naf_denom_pos p hγ₁_nonneg)
  have hneg : nafEfficiency p γ₂ - nafEfficiency p γ₁ < 0 := by
    rw [hdiff]
    exact div_neg_of_neg_of_pos hnum hden
  linarith

/-- **Teorema T48 (`naf_zeno_asymptotic_collapse`):**
    Colapso asintótico de Zeno: para toda tolerancia `ε > 0`, existe un umbral de
    ruido `γ_Z > 0` tal que para todo `γ ≥ γ_Z` la eficiencia queda por debajo de
    `η₀ + ε`. -/
theorem naf_zeno_asymptotic_collapse (p : NAFParams) {ε : ℝ} (hε : 0 < ε) :
    ∃ γ_Z > 0, ∀ γ, γ_Z ≤ γ → nafEfficiency p γ < p.η₀ + ε := by
  refine ⟨p.a / (p.d * ε), div_pos p.ha (mul_pos p.hd hε), ?_⟩
  intro γ hγ
  have hγZ_pos : 0 < p.a / (p.d * ε) := div_pos p.ha (mul_pos p.hd hε)
  have hγ_pos : 0 < γ := lt_of_lt_of_le hγZ_pos hγ
  unfold nafEfficiency
  have hden_gt : p.d * γ ^ 2 < p.b + p.c * γ + p.d * γ ^ 2 := by
    have hcg : 0 ≤ p.c * γ := mul_nonneg p.hc (le_of_lt hγ_pos)
    linarith [p.hb]
  have hden_pos : 0 < p.b + p.c * γ + p.d * γ ^ 2 := naf_denom_pos p (le_of_lt hγ_pos)
  have hdγ2_pos : 0 < p.d * γ ^ 2 := mul_pos p.hd (sq_pos_of_pos hγ_pos)
  have hstep1 : (p.a * γ) / (p.b + p.c * γ + p.d * γ ^ 2) < (p.a * γ) / (p.d * γ ^ 2) :=
    div_lt_div_of_pos_left (mul_pos p.ha hγ_pos) hdγ2_pos hden_gt
  have hsimp : (p.a * γ) / (p.d * γ ^ 2) = p.a / (p.d * γ) := by
    field_simp [ne_of_gt hγ_pos, ne_of_gt p.hd]
    ring
  have hstep2 : p.a / (p.d * γ) ≤ ε := by
    have hmul : p.a ≤ p.d * ε * γ := by
      have h1 : p.a / (p.d * ε) * (p.d * ε) ≤ γ * (p.d * ε) :=
        mul_le_mul_of_nonneg_right hγ (le_of_lt (mul_pos p.hd hε))
      have hne : p.d * ε ≠ 0 := ne_of_gt (mul_pos p.hd hε)
      rw [div_mul_cancel₀ _ hne] at h1
      linarith
    rw [div_le_iff₀ (mul_pos p.hd hγ_pos)]
    linarith
  linarith

/-- **Teorema T49 (`naf_contextual_window_exists`):**
    Para cualquier umbral funcional `η₀ < η_req < η(γ*)`, existe una ventana
    contextual acotada `0 < γ_min < γ* < γ_max` en la que el desempeño supera
    estrictamente el umbral: `∀ γ ∈ [γ_min, γ_max], η(γ) > η_req`. -/
theorem naf_contextual_window_exists (p : NAFParams) {η_req : ℝ}
    (_hlo : p.η₀ < η_req) (hhi : η_req < nafEfficiency p (nafOptimalNoise p)) :
    ∃ γ_min γ_max,
      0 < γ_min ∧ γ_min < nafOptimalNoise p ∧ nafOptimalNoise p < γ_max ∧
      ∀ γ, γ_min ≤ γ → γ ≤ γ_max → η_req < nafEfficiency p γ := by
  set γs := nafOptimalNoise p
  have hγs_pos : 0 < γs := nafOptimalNoise_pos p
  set δ := nafEfficiency p γs - η_req
  have hδ_pos : 0 < δ := sub_pos.mpr hhi
  set D_opt := p.b + p.c * γs + p.d * γs ^ 2
  have hD_opt_pos : 0 < D_opt := naf_denom_pos p (le_of_lt hγs_pos)
  set K := (δ * p.b * D_opt) / (2 * p.a * p.d * γs)
  have hK_pos : 0 < K := by
    apply div_pos
    · exact mul_pos (mul_pos hδ_pos p.hb) hD_opt_pos
    · exact mul_pos (mul_pos (mul_pos two_pos p.ha) p.hd) hγs_pos
  set r := min (γs / 2) (Real.sqrt K)
  have hr_pos : 0 < r := lt_min (half_pos hγs_pos) (Real.sqrt_pos.mpr hK_pos)
  have hr_le_half : r ≤ γs / 2 := min_le_left _ _
  have hr_le_sqrt : r ≤ Real.sqrt K := min_le_right _ _
  refine ⟨γs - r, γs + r, ?_, ?_, ?_, ?_⟩
  · linarith
  · linarith
  · linarith
  · intro γ hγ_lo hγ_hi
    have hγ_pos : 0 < γ := by linarith
    have hγ_nonneg : 0 ≤ γ := le_of_lt hγ_pos
    have hgap := naf_opt_gap_formula p hγ_nonneg
    have hdiff_sq : (γ - γs) ^ 2 ≤ r ^ 2 := by
      have habs : |γ - γs| ≤ r := abs_le.mpr ⟨by linarith, by linarith⟩
      nlinarith [sq_abs (γ - γs), abs_nonneg (γ - γs)]
    have hr_sq : r ^ 2 ≤ K := by
      calc
        r ^ 2 ≤ (Real.sqrt K) ^ 2 := by
          nlinarith [hr_pos, hr_le_sqrt]
        _ = K := Real.sq_sqrt (le_of_lt hK_pos)
    have hsq_le_K : (γ - γs) ^ 2 ≤ K := le_trans hdiff_sq hr_sq
    have hden_ge : p.b ≤ p.b + p.c * γ + p.d * γ ^ 2 := by
      have h1 : 0 ≤ p.c * γ := mul_nonneg p.hc hγ_nonneg
      have h2 : 0 ≤ p.d * γ ^ 2 := mul_nonneg (le_of_lt p.hd) (sq_nonneg γ)
      linarith
    have hden_prod_ge : D_opt * p.b ≤ D_opt * (p.b + p.c * γ + p.d * γ ^ 2) :=
      mul_le_mul_of_nonneg_left hden_ge (le_of_lt hD_opt_pos)
    have hnum_nonneg : 0 ≤ p.a * p.d * γs * (γ - γs) ^ 2 :=
      mul_nonneg (le_of_lt (mul_pos (mul_pos p.ha p.hd) hγs_pos)) (sq_nonneg _)
    have hgap_bound1 :
        nafEfficiency p γs - nafEfficiency p γ ≤
          (p.a * p.d * γs * (γ - γs) ^ 2) / (D_opt * p.b) := by
      rw [hgap]
      exact div_le_div_of_nonneg_left hnum_nonneg (mul_pos hD_opt_pos p.hb) hden_prod_ge
    have hgap_bound2 :
        (p.a * p.d * γs * (γ - γs) ^ 2) / (D_opt * p.b) ≤
          (p.a * p.d * γs * K) / (D_opt * p.b) := by
      apply div_le_div_of_nonneg_right _ (le_of_lt (mul_pos hD_opt_pos p.hb))
      exact mul_le_mul_of_nonneg_left hsq_le_K (le_of_lt (mul_pos (mul_pos p.ha p.hd) hγs_pos))
    have hK_eval : (p.a * p.d * γs * K) / (D_opt * p.b) = δ / 2 := by
      dsimp [K]
      have h1 : p.a ≠ 0 := ne_of_gt p.ha
      have h2 : p.d ≠ 0 := ne_of_gt p.hd
      have h3 : γs ≠ 0 := ne_of_gt hγs_pos
      have h4 : D_opt ≠ 0 := ne_of_gt hD_opt_pos
      have h5 : p.b ≠ 0 := ne_of_gt p.hb
      field_simp [h1, h2, h3, h4, h5]
      ring
    have hgap_lt : nafEfficiency p γs - nafEfficiency p γ < δ := by
      calc
        nafEfficiency p γs - nafEfficiency p γ
            ≤ (p.a * p.d * γs * (γ - γs) ^ 2) / (D_opt * p.b) := hgap_bound1
        _ ≤ (p.a * p.d * γs * K) / (D_opt * p.b) := hgap_bound2
        _ = δ / 2 := hK_eval
        _ < δ := half_lt_self hδ_pos
    dsimp [δ] at hgap_lt
    linarith

/-- **Teorema T50 (`naf_suprathreshold_monotone_degradation`):**
    Sin barrera subumbral ni estado oscuro (ablación supraumbral de `exp22` y
    cadena 1D de `exp16`), el perfil `η_supra(γ) = η₀ / (1 + α · γ)` coincide con
    `η₀` en `γ = 0`, degrada estrictamente el desempeño para todo `γ > 0` y es
    estrictamente decreciente en `[0, ∞)`. -/
theorem naf_suprathreshold_monotone_degradation {η₀ α : ℝ} (hη₀ : 0 < η₀) (hα : 0 < α) :
    nafSuprathreshold η₀ α 0 = η₀ ∧
      (∀ γ, 0 < γ → nafSuprathreshold η₀ α γ < η₀) ∧
      (∀ γ₁ γ₂, 0 ≤ γ₁ → γ₁ < γ₂ →
        nafSuprathreshold η₀ α γ₂ < nafSuprathreshold η₀ α γ₁) := by
  refine ⟨?_, ?_, ?_⟩
  · unfold nafSuprathreshold
    simp
  · intro γ hγ
    unfold nafSuprathreshold
    have hden_gt : 1 < 1 + α * γ := by nlinarith
    have h := div_lt_div_of_pos_left hη₀ zero_lt_one hden_gt
    simpa using h
  · intro γ₁ γ₂ hγ₁ h12
    unfold nafSuprathreshold
    have hden₁ : 0 < 1 + α * γ₁ := by nlinarith
    have hden_lt : 1 + α * γ₁ < 1 + α * γ₂ := by nlinarith
    exact div_lt_div_of_pos_left hη₀ hden₁ hden_lt

/-! ### Testigo concreto numérico (verificación de no-vacuidad) -/

/-- Testigo concreto con parámetros positivos `η₀ = 1/10, a = 1, b = 1, c = 1, d = 1`. -/
def nafWitnessParams : NAFParams where
  η₀ := 1 / 10
  a := 1
  b := 1
  c := 1
  d := 1
  ha := by norm_num
  hb := by norm_num
  hc := by norm_num
  hd := by norm_num

example :
    nafOptimalNoise nafWitnessParams = 1 ∧
      nafEfficiency nafWitnessParams 0 = 1 / 10 ∧
      nafEfficiency nafWitnessParams 1 = 13 / 30 ∧
      nafEfficiency nafWitnessParams 0 < nafEfficiency nafWitnessParams 1 ∧
      nafSuprathreshold (1 / 10) 1 1 < nafSuprathreshold (1 / 10) 1 0 := by
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · unfold nafOptimalNoise nafWitnessParams
    norm_num
  · exact naf_zero_noise_baseline nafWitnessParams
  · unfold nafEfficiency nafWitnessParams
    norm_num
  · have h := naf_strict_gain_positive_noise nafWitnessParams (show (0 : ℝ) < 1 by norm_num)
    simpa [naf_zero_noise_baseline] using h
  · have h := (naf_suprathreshold_monotone_degradation
      (show (0 : ℝ) < 1 / 10 by norm_num) (show (0 : ℝ) < 1 by norm_num)).2.1 1
      (by norm_num)
    simpa [nafSuprathreshold] using h

end

end ECIT
