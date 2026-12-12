import Mathlib.Analysis.Calculus.Deriv.MeanValue
import ECIT.Models

/-!
# ECIT — Capa 5A: Principio Dinámico Central de Persistencia Contextual (PCP-ECIT)

Formalización del Principio de Persistencia Contextual (`paper/English/ecit_first_paper_en.md`,
Sec. 7) en su formulación de flujo de gradiente determinista:

  ẋ(t) = -∇_x ℛ(x(t))

Resultados principales:
- Teorema T12 (`pcp_dissipation_rate`): a lo largo de toda trayectoria gobernada por el PCP,
  la tasa de cambio de la persistencia contextual satisface `d/dt ℛ(x(t)) = -(ℛ'(x(t)))² ≤ 0`.
- Corolario (`pcp_strict_descent_off_equilibrium`): fuera de los puntos estacionarios
  (`ℛ'(x(t)) ≠ 0`), la disipación es estrictamente negativa (`< 0`).
- Teorema T13 (`pcp_lyapunov_antitone`): `ℛ` actúa como función de Lyapunov del sistema —
  `t₁ ≤ t₂ → ℛ(x(t₂)) ≤ ℛ(x(t₁))`.
- Teorema T13b (`pcp_equilibrium_stationary`): en todo punto estacionario (`ℛ'(x(t)) = 0`),
  la tasa de disipación se anula.
-/

namespace ECIT

noncomputable section

/-- Una trayectoria `x : ℝ → ℝ` satisface el flujo de gradiente del PCP respecto de un potencial
    de persistencia `R : ℝ → ℝ` con derivada `dR : ℝ → ℝ` si `ẋ(t) = -dR(x(t))` en todo `t`. -/
structure PCPFlow (R dR x : ℝ → ℝ) : Prop where
  hasDeriv_R : ∀ u, HasDerivAt R (dR u) u
  hasDeriv_x : ∀ t, HasDerivAt x (-dR (x t)) t

/-! ### Teorema T12 — Ley de Disipación del PCP (`d/dt ℛ(x(t)) = -(ℛ'(x(t)))²`) -/

theorem pcp_dissipation_rate {R dR x : ℝ → ℝ} (hflow : PCPFlow R dR x) (t : ℝ) :
    HasDerivAt (fun s => R (x s)) (-(dR (x t)) ^ 2) t := by
  have hcomp := (hflow.hasDeriv_R (x t)).comp t (hflow.hasDeriv_x t)
  convert hcomp using 1
  ring

theorem pcp_dissipation_nonpos {R dR x : ℝ → ℝ} (_hflow : PCPFlow R dR x) (t : ℝ) :
    -(dR (x t)) ^ 2 ≤ 0 := by
  nlinarith [sq_nonneg (dR (x t))]

theorem pcp_strict_descent_off_equilibrium {R dR x : ℝ → ℝ}
    (_hflow : PCPFlow R dR x) {t : ℝ} (hne : dR (x t) ≠ 0) :
    -(dR (x t)) ^ 2 < 0 := by
  have hpos : 0 < (dR (x t)) ^ 2 := sq_pos_of_ne_zero hne
  linarith

/-! ### Teorema T13 — Teorema de Lyapunov del PCP (`t₁ ≤ t₂ → ℛ(x(t₂)) ≤ ℛ(x(t₁))`) -/

theorem pcp_lyapunov_antitone {R dR x : ℝ → ℝ} (hflow : PCPFlow R dR x) :
    Antitone (fun t => R (x t)) := by
  refine antitone_of_deriv_nonpos ?_ ?_
  · intro t
    exact (pcp_dissipation_rate hflow t).differentiableAt
  · intro t
    rw [(pcp_dissipation_rate hflow t).deriv]
    exact pcp_dissipation_nonpos hflow t

/-! ### Teorema T13b — Estacionariedad en el equilibrio (`ℛ'(x(t)) = 0`) -/

theorem pcp_equilibrium_stationary {R dR x : ℝ → ℝ} (hflow : PCPFlow R dR x)
    {t : ℝ} (heq : dR (x t) = 0) :
    HasDerivAt (fun s => R (x s)) 0 t := by
  have h := pcp_dissipation_rate hflow t
  simpa [heq] using h

end

end ECIT
