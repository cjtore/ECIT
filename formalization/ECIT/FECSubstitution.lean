import Mathlib.Data.Real.Basic
import Mathlib.Tactic
import ECIT.PrimaryAxioms
import ECIT.NoiseAssistedFacilitation

/-!
# ECIT — Capa 17: Sustitución de Fuente FEC Preservando Ventana Habitable (AX:FSW / T51–T56)

Formalización en Lean 4 del principio bi-dominio `MECH-CAND-003` → `AX:FSW`
(Sustitución de Fuente FEC Preservando Ventana Habitable / Bounded Habitable Window),
respaldado en dos dominios físicos independientes:
- `exp20` (`AST` — calentamiento mareal en Europa y Encélado, ventana de excentricidad
  `e ∈ [0.007498, 0.025777]` con irradiancia solar nula `I_solar = 0`).
- `exp28` (`BIO` — quimiosíntesis hidrotermal abisal `H₂S + 2 O₂`, ventana de flujo
  `J_H₂S ∈ [0.004739, 1.673541] mM d⁻¹` con `I_solar = 0`, inhibición Haldane y
  co-limitación por aceptor `O₂`).

Un sistema de fuente FEC (`FECSourceSystem`) combina una fuente primaria canónica `u₁`
(p. ej. irradiancia solar) con una fuente sustituta `u₂` (p. ej. disipación mareal o flujo
reductor hidrotermal), moduladas por un factor de gradiente/aceptor `η_acc ≥ 0`, frente a
un umbral mínimo de mantenimiento `F_min > 0` y una cota superior de sobrecarga, toxicidad
o colapso estructural `u_max > 0`.

Resultados principales:
- **T51 (`bilateral_habitable_window`)**: con `u₁ = 0` y `η_acc > 0` en régimen de
  capacidad suficiente (`F_min < η_acc · κ₂ · u_max`), existe una ventana acotada no vacía
  `u₂ ∈ (u_min, u_max)` con viabilidad estricta, y colapso exacto tanto en régimen
  sub-umbral (`u₂ ≤ u_min`) como en sobrecarga (`u₂ ≥ u_max`).
- **T52a (`zero_source_collapse`)**: ablación de fuente (`u₁ = 0 ∧ u₂ = 0`) implica
  `F_eff = 0` y colapso idéntico de viabilidad.
- **T52b (`zero_acceptor_collapse`)**: ablación de aceptor/gradiente (`η_acc = 0`) implica
  `F_eff = 0` y colapso idéntico de viabilidad.
- **T53 (`fec_substitution_invariance`)**: equivalencia funcional cross-domain entre dos
  sistemas físicos distintos `(S₁, S₂)` sobre la coordenada normalizada `ξ ∈ (0, 1)`,
  preservando viabilidad triádica estricta bajo `u₁ = 0` y colapso exacto en las fronteras.
- **T54 (`interior_optimum_exists`)**: existencia y unicidad de un óptimo interior
  `ξ_opt ∈ (0, 1)` que maximiza la viabilidad sobre toda la recta real.
- **T55 (`fsw_naf_interior_optimum_bridge`)**: puente estructural con Capa 16 (`AX:NAF`),
  proyectando el óptimo unimodal `γ* = √(b / d)` a una coordenada normalizada interior
  `ξ_opt ∈ (0, 1)` (capturando picos asimétricos como AST `0.526` y BIO `0.633`).
- **T56 (`fsw_apc_local_limit_bridge`)**: puente con Capa 12 (`AX:APC`,
  `apc_classical_local_limit`), mostrando que en el límite causal local 0D (`M_k = 0` para
  `k ≥ 1`) el flujo multipolar se reduce exactamente a `effectiveFlux` y se anula bajo las
  ablaciones obligatorias.
-/

namespace ECIT

open scoped BigOperators

noncomputable section

/-- Parámetros físicos explícitos de un sistema de fuente FEC con sustitución
    (`AX:FSW`). Todas las hipótesis de régimen y positividad son explícitas. -/
structure FECSourceSystem where
  /-- Coeficiente de acoplamiento de la fuente primaria canónica `u₁` (p. ej. solar). -/
  κ₁ : ℝ
  /-- Coeficiente de acoplamiento de la fuente sustituta `u₂` (p. ej. mareal o H₂S). -/
  κ₂ : ℝ
  /-- Umbral mínimo de mantenimiento energético-metabólico `F_min > 0`. -/
  F_min : ℝ
  /-- Cota superior de sobrecarga, toxicidad o colapso estructural `u_max > 0`. -/
  u_max : ℝ
  hκ₁ : 0 < κ₁
  hκ₂ : 0 < κ₂
  hF_min : 0 < F_min
  hu_max : 0 < u_max

/-- Flujo energético libre efectivo `F_eff(u₁, u₂, η_acc) = η_acc · (κ₁ · u₁ + κ₂ · u₂)`. -/
def effectiveFlux (S : FECSourceSystem) (u₁ u₂ η_acc : ℝ) : ℝ :=
  η_acc * (S.κ₁ * u₁ + S.κ₂ * u₂)

/-- Umbral inferior crítico de la fuente sustituta bajo `u₁ = 0` y `η_acc > 0`:
    `u_min = F_min / (η_acc · κ₂)`. -/
def fswMinFlux (S : FECSourceSystem) (η_acc : ℝ) : ℝ :=
  S.F_min / (η_acc * S.κ₂)

/-- Viabilidad funcional bilateral: producto de excedente energético sobre `F_min` y
    margen de seguridad frente a la frontera de sobrecarga/toxicidad `u_max`. -/
def fswViability (S : FECSourceSystem) (u₁ u₂ η_acc : ℝ) : ℝ :=
  max 0 (effectiveFlux S u₁ u₂ η_acc - S.F_min) * max 0 (1 - u₂ / S.u_max)

/-- Coordenada física asociada a una coordenada normalizada `ξ` en la ventana
    `[u_min, u_max]`: `u(ξ) = u_min + ξ · (u_max - u_min)`. -/
def fswWindowCoord (u_min u_max ξ : ℝ) : ℝ :=
  u_min + ξ * (u_max - u_min)

/-! ### Lemas auxiliares algebraicos -/

lemma fswMinFlux_pos (S : FECSourceSystem) {η_acc : ℝ} (hη : 0 < η_acc) :
    0 < fswMinFlux S η_acc := by
  unfold fswMinFlux
  exact div_pos S.hF_min (mul_pos hη S.hκ₂)

lemma fswMinFlux_lt_u_max (S : FECSourceSystem) {η_acc : ℝ} (hη : 0 < η_acc)
    (hcap : S.F_min < η_acc * S.κ₂ * S.u_max) :
    fswMinFlux S η_acc < S.u_max := by
  unfold fswMinFlux
  rw [div_lt_iff₀ (mul_pos hη S.hκ₂)]
  linarith

lemma fswViability_nonneg (S : FECSourceSystem) (u₁ u₂ η_acc : ℝ) :
    0 ≤ fswViability S u₁ u₂ η_acc := by
  unfold fswViability
  exact mul_nonneg (le_max_left 0 _) (le_max_left 0 _)

lemma fswViability_interior_formula (S : FECSourceSystem) {η_acc u₂ : ℝ}
    (hη : 0 < η_acc)
    (hlo : fswMinFlux S η_acc < u₂) (hhi : u₂ < S.u_max) :
    fswViability S 0 u₂ η_acc =
      (η_acc * S.κ₂ / S.u_max) * (u₂ - fswMinFlux S η_acc) * (S.u_max - u₂) := by
  have hηκ : 0 < η_acc * S.κ₂ := mul_pos hη S.hκ₂
  have hflux_gt : S.F_min < effectiveFlux S 0 u₂ η_acc := by
    unfold effectiveFlux
    have h1 : S.F_min < u₂ * (η_acc * S.κ₂) := (div_lt_iff₀ hηκ).mp hlo
    linarith
  have hmargin_pos : 0 < 1 - u₂ / S.u_max := by
    have h1 : u₂ / S.u_max < 1 := (div_lt_one S.hu_max).mpr hhi
    linarith
  unfold fswViability
  rw [max_eq_right (le_of_lt (sub_pos.mpr hflux_gt)), max_eq_right (le_of_lt hmargin_pos)]
  unfold effectiveFlux fswMinFlux
  have hηκ_ne : η_acc * S.κ₂ ≠ 0 := ne_of_gt hηκ
  have hu_ne : S.u_max ≠ 0 := ne_of_gt S.hu_max
  field_simp [hηκ_ne, hu_ne]
  ring

/-! ### Teoremas principales de la Capa 17 (T51–T56) -/

/-- **Teorema T51 (`bilateral_habitable_window`):**
    Con fuente primaria anulada (`u₁ = 0`), gradiente/aceptor activo (`η_acc > 0`) y
    capacidad sustituta suficiente (`F_min < η_acc · κ₂ · u_max`), existe una ventana
    habitable bilateral acotada `0 < u_min < u_max` con viabilidad estricta en su interior
    y colapso exacto tanto en régimen sub-umbral (`u₂ ≤ u_min`) como en sobrecarga
    (`u₂ ≥ u_max`). -/
theorem bilateral_habitable_window (S : FECSourceSystem) {η_acc : ℝ}
    (hη : 0 < η_acc) (hcap : S.F_min < η_acc * S.κ₂ * S.u_max) :
    0 < fswMinFlux S η_acc ∧
      fswMinFlux S η_acc < S.u_max ∧
      (∀ u₂, fswMinFlux S η_acc < u₂ → u₂ < S.u_max →
        0 < fswViability S 0 u₂ η_acc) ∧
      (∀ u₂, u₂ ≤ fswMinFlux S η_acc →
        fswViability S 0 u₂ η_acc = 0) ∧
      (∀ u₂, S.u_max ≤ u₂ →
        fswViability S 0 u₂ η_acc = 0) := by
  have hηκ : 0 < η_acc * S.κ₂ := mul_pos hη S.hκ₂
  refine ⟨fswMinFlux_pos S hη, fswMinFlux_lt_u_max S hη hcap, ?_, ?_, ?_⟩
  · intro u₂ hlo hhi
    rw [fswViability_interior_formula S hη hlo hhi]
    exact mul_pos (mul_pos (div_pos hηκ S.hu_max) (sub_pos.mpr hlo)) (sub_pos.mpr hhi)
  · intro u₂ hle
    have hflux_le : effectiveFlux S 0 u₂ η_acc ≤ S.F_min := by
      unfold effectiveFlux
      have h1 : u₂ * (η_acc * S.κ₂) ≤ S.F_min := (le_div_iff₀ hηκ).mp hle
      linarith
    unfold fswViability
    rw [max_eq_left (sub_nonpos.mpr hflux_le), zero_mul]
  · intro u₂ hge
    have hmargin_le : 1 - u₂ / S.u_max ≤ 0 := by
      have h1 : 1 ≤ u₂ / S.u_max := (one_le_div S.hu_max).mpr hge
      linarith
    unfold fswViability
    rw [max_eq_left hmargin_le, mul_zero]

/-- **Teorema T52a (`zero_source_collapse`):**
    Ablación obligatoria de fuentes: si `u₁ = 0` y `u₂ = 0`, el flujo efectivo se anula
    (`F_eff = 0`) y la viabilidad colapsa idénticamente para cualquier `η_acc`. -/
theorem zero_source_collapse (S : FECSourceSystem) (η_acc : ℝ) :
    effectiveFlux S 0 0 η_acc = 0 ∧ fswViability S 0 0 η_acc = 0 := by
  have hflux : effectiveFlux S 0 0 η_acc = 0 := by
    unfold effectiveFlux
    ring
  refine ⟨hflux, ?_⟩
  unfold fswViability
  rw [hflux]
  have hneg : 0 - S.F_min ≤ 0 := by linarith [S.hF_min]
  rw [max_eq_left hneg, zero_mul]

/-- **Teorema T52b (`zero_acceptor_collapse`):**
    Ablación obligatoria de gradiente/aceptor: si `η_acc = 0` (p. ej. `O_amb = 0` en
    `exp28`), el flujo efectivo se anula (`F_eff = 0`) y la viabilidad colapsa
    idénticamente para cualquier combinación de fuentes `(u₁, u₂)`. -/
theorem zero_acceptor_collapse (S : FECSourceSystem) (u₁ u₂ : ℝ) :
    effectiveFlux S u₁ u₂ 0 = 0 ∧ fswViability S u₁ u₂ 0 = 0 := by
  have hflux : effectiveFlux S u₁ u₂ 0 = 0 := by
    unfold effectiveFlux
    ring
  refine ⟨hflux, ?_⟩
  unfold fswViability
  rw [hflux]
  have hneg : 0 - S.F_min ≤ 0 := by linarith [S.hF_min]
  rw [max_eq_left hneg, zero_mul]

/-- **Teorema T53 (`fec_substitution_invariance`):**
    Equivalencia funcional por sustitución cross-domain: dados dos sistemas físicos
    distintos `(S₁, S₂)` (p. ej. AST mareal y BIO hidrotermal) con aceptores activos
    `η₁, η₂ > 0` y capacidad suficiente, anular la fuente primaria canónica (`u₁ = 0`)
    preserva simultáneamente la viabilidad estricta en ambos dominios para toda coordenada
    normalizada interior `ξ ∈ (0, 1)`, así como el colapso exacto en las fronteras
    `ξ ≤ 0` y `ξ ≥ 1`. -/
theorem fec_substitution_invariance (S₁ S₂ : FECSourceSystem) {η₁ η₂ : ℝ}
    (hη₁ : 0 < η₁) (hη₂ : 0 < η₂)
    (hcap₁ : S₁.F_min < η₁ * S₁.κ₂ * S₁.u_max)
    (hcap₂ : S₂.F_min < η₂ * S₂.κ₂ * S₂.u_max) :
    (∀ ξ, 0 < ξ → ξ < 1 →
      0 < fswViability S₁ 0 (fswWindowCoord (fswMinFlux S₁ η₁) S₁.u_max ξ) η₁ ∧
      0 < fswViability S₂ 0 (fswWindowCoord (fswMinFlux S₂ η₂) S₂.u_max ξ) η₂) ∧
    (∀ ξ, ξ ≤ 0 →
      fswViability S₁ 0 (fswWindowCoord (fswMinFlux S₁ η₁) S₁.u_max ξ) η₁ = 0 ∧
      fswViability S₂ 0 (fswWindowCoord (fswMinFlux S₂ η₂) S₂.u_max ξ) η₂ = 0) ∧
    (∀ ξ, 1 ≤ ξ →
      fswViability S₁ 0 (fswWindowCoord (fswMinFlux S₁ η₁) S₁.u_max ξ) η₁ = 0 ∧
      fswViability S₂ 0 (fswWindowCoord (fswMinFlux S₂ η₂) S₂.u_max ξ) η₂ = 0) := by
  have hw₁ := bilateral_habitable_window S₁ hη₁ hcap₁
  have hw₂ := bilateral_habitable_window S₂ hη₂ hcap₂
  have hd₁ : 0 < S₁.u_max - fswMinFlux S₁ η₁ := sub_pos.mpr hw₁.2.1
  have hd₂ : 0 < S₂.u_max - fswMinFlux S₂ η₂ := sub_pos.mpr hw₂.2.1
  refine ⟨?_, ?_, ?_⟩
  · intro ξ hξ0 hξ1
    refine ⟨hw₁.2.2.1 _ ?_ ?_, hw₂.2.2.1 _ ?_ ?_⟩
    · unfold fswWindowCoord; nlinarith
    · unfold fswWindowCoord; nlinarith
    · unfold fswWindowCoord; nlinarith
    · unfold fswWindowCoord; nlinarith
  · intro ξ hξ0
    refine ⟨hw₁.2.2.2.1 _ ?_, hw₂.2.2.2.1 _ ?_⟩
    · unfold fswWindowCoord; nlinarith
    · unfold fswWindowCoord; nlinarith
  · intro ξ hξ1
    refine ⟨hw₁.2.2.2.2 _ ?_, hw₂.2.2.2.2 _ ?_⟩
    · unfold fswWindowCoord; nlinarith
    · unfold fswWindowCoord; nlinarith

/-- **Teorema T54 (`interior_optimum_exists`):**
    Para todo sistema `FECSourceSystem` en régimen habitable (`η_acc > 0`,
    `F_min < η_acc · κ₂ · u_max`), existe una coordenada normalizada interior
    `ξ_opt ∈ (0, 1)` cuyo punto asociado `u_opt = fswWindowCoord u_min u_max ξ_opt`
    alcanza viabilidad estrictamente positiva y maximiza globalmente `fswViability` sobre
    todo `u₂ ∈ ℝ` (con desigualdad estricta para todo `u₂ ≠ u_opt`). -/
theorem interior_optimum_exists (S : FECSourceSystem) {η_acc : ℝ}
    (hη : 0 < η_acc) (hcap : S.F_min < η_acc * S.κ₂ * S.u_max) :
    ∃ ξ_opt, 0 < ξ_opt ∧ ξ_opt < 1 ∧
      let u_opt := fswWindowCoord (fswMinFlux S η_acc) S.u_max ξ_opt
      0 < fswViability S 0 u_opt η_acc ∧
      (∀ u₂, fswViability S 0 u₂ η_acc ≤ fswViability S 0 u_opt η_acc) ∧
      (∀ u₂, u₂ ≠ u_opt → fswViability S 0 u₂ η_acc < fswViability S 0 u_opt η_acc) := by
  have hw := bilateral_habitable_window S hη hcap
  set u_min := fswMinFlux S η_acc
  have hlt : u_min < S.u_max := hw.2.1
  have hηκ : 0 < η_acc * S.κ₂ := mul_pos hη S.hκ₂
  have hc_pos : 0 < η_acc * S.κ₂ / S.u_max := div_pos hηκ S.hu_max
  refine ⟨1 / 2, by norm_num, by norm_num, ?_⟩
  dsimp only
  set u_opt := fswWindowCoord u_min S.u_max (1 / 2)
  have hu_opt_eq : u_opt = (u_min + S.u_max) / 2 := by
    dsimp only [u_opt, fswWindowCoord]
    ring
  have hopt_lo : u_min < u_opt := by linarith
  have hopt_hi : u_opt < S.u_max := by linarith
  have hopt_pos : 0 < fswViability S 0 u_opt η_acc := hw.2.2.1 u_opt hopt_lo hopt_hi
  have hopt_val :
      fswViability S 0 u_opt η_acc =
        (η_acc * S.κ₂ / S.u_max) * ((S.u_max - u_min) ^ 2 / 4) := by
    rw [fswViability_interior_formula S hη hopt_lo hopt_hi, hu_opt_eq]
    ring
  refine ⟨hopt_pos, ?_, ?_⟩
  · intro u₂
    by_cases hle : u₂ ≤ u_min
    · rw [hw.2.2.2.1 u₂ hle]
      exact le_of_lt hopt_pos
    · push_neg at hle
      by_cases hge : S.u_max ≤ u₂
      · rw [hw.2.2.2.2 u₂ hge]
        exact le_of_lt hopt_pos
      · push_neg at hge
        rw [fswViability_interior_formula S hη hle hge, hopt_val]
        have hsq : 0 ≤ (u₂ - u_opt) ^ 2 := sq_nonneg _
        have hident :
            (S.u_max - u_min) ^ 2 / 4 - (u₂ - u_min) * (S.u_max - u₂) =
              (u₂ - u_opt) ^ 2 := by
          rw [hu_opt_eq]
          ring
        have hprod : (u₂ - u_min) * (S.u_max - u₂) ≤ (S.u_max - u_min) ^ 2 / 4 := by
          linarith
        have hmul := mul_le_mul_of_nonneg_left hprod (le_of_lt hc_pos)
        linarith
  · intro u₂ hne
    by_cases hle : u₂ ≤ u_min
    · rw [hw.2.2.2.1 u₂ hle]
      exact hopt_pos
    · push_neg at hle
      by_cases hge : S.u_max ≤ u₂
      · rw [hw.2.2.2.2 u₂ hge]
        exact hopt_pos
      · push_neg at hge
        rw [fswViability_interior_formula S hη hle hge, hopt_val]
        have hsq : 0 < (u₂ - u_opt) ^ 2 := sq_pos_of_ne_zero (sub_ne_zero.mpr hne)
        have hident :
            (S.u_max - u_min) ^ 2 / 4 - (u₂ - u_min) * (S.u_max - u₂) =
              (u₂ - u_opt) ^ 2 := by
          rw [hu_opt_eq]
          ring
        have hprod : (u₂ - u_min) * (S.u_max - u₂) < (S.u_max - u_min) ^ 2 / 4 := by
          linarith
        have hmul := mul_lt_mul_of_pos_left hprod hc_pos
        linarith

/-! ### Puentes estructurales con Capas 16 (`AX:NAF`) y 12 (`AX:APC`) -/

/-- **Teorema T55 (`fsw_naf_interior_optimum_bridge`):**
    Puente con Capa 16 (`NoiseAssistedFacilitation` / `AX:NAF`): si un perfil unimodal
    racional `p : NAFParams` tiene su óptimo único `γ* = √(b / d)` dentro de la ventana
    habitable `(u_min, u_max)` de un sistema `FECSourceSystem`, entonces su coordenada
    normalizada `ξ_opt = (γ* - u_min) / (u_max - u_min)` pertenece estrictamente a `(0, 1)`,
    recupera exactamente `γ*` vía `fswWindowCoord` y realiza el máximo global único de
    `nafEfficiency p` sobre toda la ventana `[u_min, u_max]`. -/
theorem fsw_naf_interior_optimum_bridge (S : FECSourceSystem) (p : NAFParams) {η_acc : ℝ}
    (hη : 0 < η_acc)
    (hlo : fswMinFlux S η_acc < nafOptimalNoise p)
    (hhi : nafOptimalNoise p < S.u_max) :
    ∃ ξ_opt, 0 < ξ_opt ∧ ξ_opt < 1 ∧
      fswWindowCoord (fswMinFlux S η_acc) S.u_max ξ_opt = nafOptimalNoise p ∧
      (∀ u₂, fswMinFlux S η_acc ≤ u₂ → u₂ ≤ S.u_max →
        nafEfficiency p u₂ ≤ nafEfficiency p (nafOptimalNoise p)) ∧
      (∀ u₂, fswMinFlux S η_acc ≤ u₂ → u₂ ≤ S.u_max → u₂ ≠ nafOptimalNoise p →
        nafEfficiency p u₂ < nafEfficiency p (nafOptimalNoise p)) := by
  set u_min := fswMinFlux S η_acc
  have hu_min_pos : 0 < u_min := fswMinFlux_pos S hη
  have hspan : 0 < S.u_max - u_min := sub_pos.mpr (lt_trans hlo hhi)
  have hnaf := naf_unique_optimum_at_sqrt p
  refine ⟨(nafOptimalNoise p - u_min) / (S.u_max - u_min), ?_, ?_, ?_, ?_, ?_⟩
  · exact div_pos (sub_pos.mpr hlo) hspan
  · rw [div_lt_one hspan]
    linarith
  · unfold fswWindowCoord
    have hspan_ne : S.u_max - u_min ≠ 0 := ne_of_gt hspan
    field_simp [hspan_ne]
  · intro u₂ hu_lo _
    exact hnaf.2.1 u₂ (le_trans (le_of_lt hu_min_pos) hu_lo)
  · intro u₂ hu_lo _ hne
    exact hnaf.2.2 u₂ (le_trans (le_of_lt hu_min_pos) hu_lo) hne

/-- **Teorema T56 (`fsw_apc_local_limit_bridge`):**
    Puente con Capa 12 (`PrimaryAxioms` / `AX:APC`, `apc_classical_local_limit`): en el
    límite causal local 0D bien mezclado (`M k = 0` para `k ≥ 1`, como en `exp28`), el
    flujo multipolar polivalente con monopolo `M 0 = effectiveFlux S u₁ u₂ η_acc` coincide
    exactamente con `effectiveFlux S u₁ u₂ η_acc`, y se anula bajo las ablaciones
    obligatorias de fuente (`u₁ = 0, u₂ = 0`) o aceptor (`η_acc = 0`). -/
theorem fsw_apc_local_limit_bridge (S : FECSourceSystem) (M : ℕ → ℝ) (N : ℕ)
    (u₁ u₂ η_acc : ℝ)
    (hmono : M 0 = effectiveFlux S u₁ u₂ η_acc)
    (hlocal : ∀ k, 1 ≤ k → M k = 0) :
    (∑ k ∈ Finset.range (N + 1), (-1 : ℝ) ^ k * M k = effectiveFlux S u₁ u₂ η_acc) ∧
    ((u₁ = 0 ∧ u₂ = 0) ∨ η_acc = 0 →
      ∑ k ∈ Finset.range (N + 1), (-1 : ℝ) ^ k * M k = 0) := by
  have hsum : ∑ k ∈ Finset.range (N + 1), (-1 : ℝ) ^ k * M k = effectiveFlux S u₁ u₂ η_acc := by
    rw [apc_classical_local_limit M N hlocal, hmono]
  refine ⟨hsum, ?_⟩
  intro hab
  rw [hsum]
  rcases hab with ⟨rfl, rfl⟩ | rfl
  · exact (zero_source_collapse S η_acc).1
  · exact (zero_acceptor_collapse S u₁ u₂).1

/-! ### Testigos concretos numéricos (verificación de no-vacuidad bi-dominio) -/

/-- Testigo concreto representativo del régimen mareal (`AST`, tipo `exp20`). -/
def fswWitnessTidal : FECSourceSystem where
  κ₁ := 1
  κ₂ := 200
  F_min := 3 / 2
  u_max := 1 / 40
  hκ₁ := by norm_num
  hκ₂ := by norm_num
  hF_min := by norm_num
  hu_max := by norm_num

/-- Testigo concreto representativo del régimen hidrotermal (`BIO`, tipo `exp28`). -/
def fswWitnessHydrothermal : FECSourceSystem where
  κ₁ := 1
  κ₂ := 20
  F_min := 1 / 10
  u_max := 3 / 2
  hκ₁ := by norm_num
  hκ₂ := by norm_num
  hF_min := by norm_num
  hu_max := by norm_num

example :
    fswMinFlux fswWitnessTidal 1 = 3 / 400 ∧
      fswMinFlux fswWitnessHydrothermal 1 = 1 / 200 ∧
      0 < fswViability fswWitnessTidal 0
        (fswWindowCoord (fswMinFlux fswWitnessTidal 1) fswWitnessTidal.u_max (1 / 2)) 1 ∧
      0 < fswViability fswWitnessHydrothermal 0
        (fswWindowCoord (fswMinFlux fswWitnessHydrothermal 1) fswWitnessHydrothermal.u_max (1 / 2)) 1 ∧
      fswViability fswWitnessHydrothermal 0 0 1 = 0 ∧
      fswViability fswWitnessHydrothermal 0 (1 / 2) 0 = 0 := by
  have hinv := fec_substitution_invariance fswWitnessTidal fswWitnessHydrothermal
    (show (0 : ℝ) < 1 by norm_num) (show (0 : ℝ) < 1 by norm_num)
    (by unfold fswWitnessTidal; norm_num) (by unfold fswWitnessHydrothermal; norm_num)
  have hmid := hinv.1 (1 / 2) (by norm_num) (by norm_num)
  refine ⟨?_, ?_, hmid.1, hmid.2, ?_, ?_⟩
  · unfold fswMinFlux fswWitnessTidal; norm_num
  · unfold fswMinFlux fswWitnessHydrothermal; norm_num
  · exact (zero_source_collapse fswWitnessHydrothermal 1).2
  · exact (zero_acceptor_collapse fswWitnessHydrothermal 0 (1 / 2)).2

end

end ECIT
