import Mathlib.Analysis.SpecialFunctions.Sqrt
import ECIT.PCP
import ECIT.RelationalTime

/-!
# ECIT — Capa 6: Verificación Formal de Fuerza–Energía–Campo

Formalización en Lean 4 de las derivaciones analíticas clave de
`theory/fuerza_energia_campo/fuerza_energia_campo.md` (v2.0):

- Teorema T16 (`relational_energy_rate` y `relational_energy_monotone`):
  Para todo flujo PCP (`ẋ = -ℛ'(x)`), la energía relacional `E_τ(t) = -ℛ(x(t))` satisface
  `dE_τ/dt = +(ℛ'(x(t)))² ≥ 0` y es monótonamente no decreciente.
- Teorema T17 (`relational_velocity_hasDerivAt`, `relational_accel_formula` y
  `relational_accel_classical_limit`):
  Derivación exacta por regla de la cadena de la aceleración relacional
  `a_τ(t) = (1 + g(t)²) a(t) + g(t) g'(t) v(t)` y recuperación de `a_τ = a` cuando `g(t) = 0`.
- Teorema T18 (`hessian_metric_pos_def_2d`):
  En 2D, todo Hessiano simétrico que satisface el criterio de Sylvester (`g₁₁ > 0` y
  `g₁₁ g₂₂ - g₁₂² > 0`) define una forma cuadrática estrictamente definida positiva
  (métrica contextual emergente local del Axioma ASR).
-/

namespace ECIT

noncomputable section

/-! ### Teorema T16 — Dinámica y monotonicidad de la energía relacional `E_τ = -ℛ` -/

theorem relational_energy_rate {R dR x : ℝ → ℝ} (hflow : PCPFlow R dR x) (t : ℝ) :
    HasDerivAt (fun s => -R (x s)) ((dR (x t)) ^ 2) t := by
  have h := (pcp_dissipation_rate hflow t).neg
  convert h using 1
  ring


theorem relational_energy_monotone {R dR x : ℝ → ℝ} (hflow : PCPFlow R dR x) :
    Monotone (fun t => -R (x t)) := by
  intro t₁ t₂ hle
  exact neg_le_neg (pcp_lyapunov_antitone hflow hle)

/-! ### Teorema T17 — Aceleración relacional `a_τ` y límite newtoniano -/

/-- Velocidad relacional `v_τ(t) = √(1 + g(t)²) · v(t)`. -/
def relationalVelocity (g v : ℝ → ℝ) (t : ℝ) : ℝ :=
  Real.sqrt (1 + (g t) ^ 2) * v t

/-- Derivada temporal de `v_τ(t)` respecto del tiempo reloj `t`. -/
theorem relational_velocity_hasDerivAt {g dg v a : ℝ → ℝ} {t : ℝ}
    (hg : HasDerivAt g (dg t) t) (hv : HasDerivAt v (a t) t) :
    HasDerivAt (relationalVelocity g v)
      ((g t * dg t / Real.sqrt (1 + (g t) ^ 2)) * v t +
        Real.sqrt (1 + (g t) ^ 2) * a t) t := by
  unfold relationalVelocity
  have hsq : HasDerivAt (fun s => (g s) ^ 2) (2 * g t ^ (2 - 1) * dg t) t := hg.pow 2
  have hadd : HasDerivAt (fun s => 1 + (g s) ^ 2) (2 * g t ^ (2 - 1) * dg t) t :=
    hsq.const_add 1
  have hne : 1 + (g t) ^ 2 ≠ 0 := by nlinarith [sq_nonneg (g t)]
  have hsqrt : HasDerivAt (fun s => Real.sqrt (1 + (g s) ^ 2))
      ((2 * g t ^ (2 - 1) * dg t) / (2 * Real.sqrt (1 + (g t) ^ 2))) t :=
    hadd.sqrt hne
  have hmul := hsqrt.mul hv
  have hpos : Real.sqrt (1 + (g t) ^ 2) ≠ 0 := ne_of_gt (sqrt_one_add_sq_pos (g t))
  convert hmul using 1
  field_simp [hpos]
  ring

/-- Identidad exacta de aceleración relacional:
    `a_τ(t) = √(1 + g(t)²) · (dv_τ/dt) = (1 + g(t)²) a(t) + g(t) g'(t) v(t)`. -/
theorem relational_accel_formula (g dg v a : ℝ) :
    Real.sqrt (1 + g ^ 2) *
        ((g * dg / Real.sqrt (1 + g ^ 2)) * v + Real.sqrt (1 + g ^ 2) * a) =
      (1 + g ^ 2) * a + g * dg * v := by
  have hnn : 0 ≤ 1 + g ^ 2 := by nlinarith [sq_nonneg g]
  have hpos : Real.sqrt (1 + g ^ 2) ≠ 0 := ne_of_gt (sqrt_one_add_sq_pos g)
  have hsq : Real.sqrt (1 + g ^ 2) * Real.sqrt (1 + g ^ 2) = 1 + g ^ 2 :=
    Real.mul_self_sqrt hnn
  field_simp [hpos]
  have hmul : Real.sqrt (1 + g ^ 2) * a * Real.sqrt (1 + g ^ 2) = (1 + g ^ 2) * a := by
    calc Real.sqrt (1 + g ^ 2) * a * Real.sqrt (1 + g ^ 2)
        = (Real.sqrt (1 + g ^ 2) * Real.sqrt (1 + g ^ 2)) * a := by ring
      _ = (1 + g ^ 2) * a := by rw [hsq]
  linarith

/-- Recuperación exacta de la aceleración clásica cuando `g = ‖∇_I E‖ = 0`. -/
theorem relational_accel_classical_limit (dg v a : ℝ) :
    (1 + (0 : ℝ) ^ 2) * a + 0 * dg * v = a := by
  ring

/-! ### Teorema T18 — Métrica emergente local 2D (positividad definida por Sylvester) -/

/-- Forma cuadrática asociada al tensor Hessiano simétrico `g_{ab} = ∂²ℛ / ∂C^a ∂C^b` en 2D. -/
def hessianQuad2D (g₁₁ g₁₂ g₂₂ u v : ℝ) : ℝ :=
  g₁₁ * u ^ 2 + 2 * g₁₂ * u * v + g₂₂ * v ^ 2

theorem hessian_metric_pos_def_2d {g₁₁ g₁₂ g₂₂ u v : ℝ}
    (hg11 : 0 < g₁₁) (hdet : 0 < g₁₁ * g₂₂ - g₁₂ ^ 2)
    (hne : u ≠ 0 ∨ v ≠ 0) :
    0 < hessianQuad2D g₁₁ g₁₂ g₂₂ u v := by
  unfold hessianQuad2D
  have hid : g₁₁ * (g₁₁ * u ^ 2 + 2 * g₁₂ * u * v + g₂₂ * v ^ 2) =
      (g₁₁ * u + g₁₂ * v) ^ 2 + (g₁₁ * g₂₂ - g₁₂ ^ 2) * v ^ 2 := by
    ring
  have hpos_prod : 0 < g₁₁ * (g₁₁ * u ^ 2 + 2 * g₁₂ * u * v + g₂₂ * v ^ 2) := by
    rw [hid]
    by_cases hv : v = 0
    · subst hv
      have hu : u ≠ 0 := hne.resolve_right (by simp)
      have hgu : g₁₁ * u ≠ 0 := mul_ne_zero (ne_of_gt hg11) hu
      have hsq : 0 < (g₁₁ * u) ^ 2 := sq_pos_of_ne_zero hgu
      nlinarith
    · have hv2 : 0 < v ^ 2 := sq_pos_of_ne_zero hv
      have hterm : 0 < (g₁₁ * g₂₂ - g₁₂ ^ 2) * v ^ 2 := mul_pos hdet hv2
      nlinarith [sq_nonneg (g₁₁ * u + g₁₂ * v)]
  nlinarith

end

end ECIT
