import Mathlib.Analysis.Calculus.Deriv.Pow
import Mathlib.Analysis.Calculus.Deriv.Add
import Mathlib.Analysis.Calculus.Deriv.Mul
import ECIT.Triad
import ECIT.RelationalTime

/-!
# ECIT — Capa 3: Modelo de Consistencia (Teorema T6) y Puente Fuerza–Energía–Campo

Construcción de un modelo euclídeo concreto sobre `ℝ` que satisface:
1. Un funcional cuadrático de persistencia contextual `R_quad(x, c) = (α/2)(x - c)² + β`.
2. La relación variacional `F = -∇_x R` de `theory/fuerza_energia_campo/fuerza_energia_campo.md`.
3. La energía relacional `E_τ = -R` y el equilibrio estable en `x = c` cuando `α > 0`.

Esto garantiza que el núcleo mínimo de ECIT admite modelos no triviales y es lógicamente consistente.
-/

namespace ECIT
noncomputable section

/-- Funcional cuadrático de persistencia contextual `R(x, c) = (α / 2) * (x - c)^2 + β`. -/
def R_quad (α β c x : ℝ) : ℝ :=
  (α / 2) * (x - c) ^ 2 + β

/-- Fuerza relacional definida como `F = -∂R/∂x = -α (x - c)`. -/
def F_quad (α c x : ℝ) : ℝ :=
  -α * (x - c)

/-- Energía relacional `E_τ = -R`. -/
def E_rel (α β c x : ℝ) : ℝ :=
  -R_quad α β c x

/-! ### Teorema T6a — Derivación variacional `F = -∂R/∂x` -/

theorem force_eq_neg_deriv_R (α β c x : ℝ) :
    HasDerivAt (R_quad α β c) (-F_quad α c x) x := by
  unfold R_quad F_quad
  have hsub : HasDerivAt (fun u : ℝ => u - c) 1 x := (hasDerivAt_id x).sub_const c
  have hsq : HasDerivAt (fun u : ℝ => (u - c) ^ 2) (2 * (x - c) ^ (2 - 1) * 1) x :=
    hsub.pow 2
  have hmul : HasDerivAt (fun u : ℝ => (α / 2) * (u - c) ^ 2)
      ((α / 2) * (2 * (x - c) ^ (2 - 1) * 1)) x :=
    hsq.const_mul (α / 2)
  have hadd : HasDerivAt (fun u : ℝ => (α / 2) * (u - c) ^ 2 + β)
      ((α / 2) * (2 * (x - c) ^ (2 - 1) * 1)) x :=
    hmul.add_const β
  convert hadd using 1
  ring

/-! ### Teorema T6b — Equilibrio contextual y mínimo global de `R` -/

theorem equilibrium_iff_force_zero {α c x : ℝ} (hα : 0 < α) :
    F_quad α c x = 0 ↔ x = c := by
  unfold F_quad
  constructor
  · intro h
    have hne : -α ≠ 0 := by linarith
    have hxc : x - c = 0 := (mul_eq_zero.mp h).resolve_left hne
    linarith
  · intro h
    simp [h]

theorem R_quad_min_at_context {α β c x : ℝ} (hα : 0 ≤ α) :
    R_quad α β c c ≤ R_quad α β c x := by
  unfold R_quad
  have hsq : 0 ≤ (x - c) ^ 2 := sq_nonneg (x - c)
  have hhalf : 0 ≤ α / 2 := by linarith
  have hprod : 0 ≤ (α / 2) * (x - c) ^ 2 := mul_nonneg hhalf hsq
  linarith

/-- En el equilibrio (`x = c`), la energía relacional `E_τ = -R` alcanza su máximo. -/
theorem E_rel_max_at_context {α β c x : ℝ} (hα : 0 ≤ α) :
    E_rel α β c x ≤ E_rel α β c c := by
  unfold E_rel
  linarith [R_quad_min_at_context (α := α) (β := β) (c := c) (x := x) hα]

end
end ECIT
