import Mathlib.Analysis.SpecialFunctions.Log.Basic
import ECIT.PCP

/-!
# ECIT — Capa 10 (IDEA-008): Cadenas ICE, Finitud Estructural e Incremento Contextual

Formalización del núcleo matemático de `theory/cadenas_ice/cadenas_ice.md` y
`theory/incremento_contextual/incremento_contextual.md`:

- Teorema T29 (`chain_length_bound`): si el costo mínimo crece multiplicativamente entre
  niveles (`R₀ * κ ^ n ≤ R_n`, con `R₀ > 0`, `κ > 1`) y la cadena permanece por debajo del
  umbral crítico `R_c` (`R_n ≤ R_c`), entonces la longitud de la cadena está acotada
  superiormente por `(n : ℝ) ≤ Real.log (R_c / R₀) / Real.log κ`.
- Teorema T30 (`subsumption_chain_preserves_R` y `subsumption_chain_injective`): principio
  de subsunción jerárquica — la composición de inmersiones consecutivas `ι₁ : α → β` y
  `ι₂ : β → γ` que preservan el funcional `ℛ` conserva exactamente `ℛ` y la inyectividad.
- Teorema T31a (`order_param_bounds`): el parámetro de orden estructural
  `Ω(S, S_max) = 1 - S / S_max` permanece estrictamente en `[0, 1]` cuando `0 ≤ S ≤ S_max`
  y `0 < S_max`.
- Teorema T31b (`order_param_pcp_evolution`): bajo un flujo determinista del PCP
  (`PCPFlow R dR x`), la evolución intra-nivel del parámetro de orden satisface exactamente
  `d/dt Ω(x(t)) = -(Ω'(x(t)) * ℛ'(x(t)))`, sin requerir un tercer operador primitivo `Θ`.
-/

namespace ECIT

noncomputable section

/-! ### Teorema T29 — Finitud estructural de cadenas ICE bajo crecimiento multiplicativo -/

theorem chain_length_bound {R₀ R_n R_c κ : ℝ} {n : ℕ}
    (hR0 : 0 < R₀) (hκ : 1 < κ)
    (hgrowth : R₀ * κ ^ n ≤ R_n) (hbound : R_n ≤ R_c) :
    (n : ℝ) ≤ Real.log (R_c / R₀) / Real.log κ := by
  have h1 : κ ^ n ≤ R_c / R₀ := by
    rw [le_div_iff₀ hR0]
    linarith
  have hκpos : 0 < κ := by linarith
  have hpowpos : 0 < κ ^ n := pow_pos hκpos n
  have hlog : Real.log (κ ^ n) ≤ Real.log (R_c / R₀) := Real.log_le_log hpowpos h1
  rw [Real.log_pow] at hlog
  have hlogκ : 0 < Real.log κ := Real.log_pos hκ
  exact (le_div_iff₀ hlogκ).mpr hlog

/-! ### Teorema T30 — Principio de subsunción jerárquica (composición transitiva) -/

theorem subsumption_chain_preserves_R {α β γ : Type*}
    {R₁ : α → ℝ} {R₂ : β → ℝ} {R₃ : γ → ℝ}
    {ι₁ : α → β} {ι₂ : β → γ}
    (h1 : ∀ x, R₂ (ι₁ x) = R₁ x) (h2 : ∀ y, R₃ (ι₂ y) = R₂ y) (x : α) :
    R₃ (ι₂ (ι₁ x)) = R₁ x := by
  rw [h2 (ι₁ x), h1 x]

theorem subsumption_chain_injective {α β γ : Type*}
    {ι₁ : α → β} {ι₂ : β → γ}
    (h1 : Function.Injective ι₁) (h2 : Function.Injective ι₂) :
    Function.Injective (ι₂ ∘ ι₁) :=
  h2.comp h1

/-! ### Teorema T31 — Parámetro de orden estructural `Ω` y evolución intra-nivel PCP -/

/-- Parámetro de orden estructural `Ω(S, S_max) = 1 - S / S_max`. -/
def orderParam (S S_max : ℝ) : ℝ := 1 - S / S_max

theorem order_param_bounds {S S_max : ℝ} (hS0 : 0 ≤ S) (hSmax : 0 < S_max) (hle : S ≤ S_max) :
    0 ≤ orderParam S S_max ∧ orderParam S S_max ≤ 1 := by
  unfold orderParam
  have hdiv_nonneg : 0 ≤ S / S_max := div_nonneg hS0 (le_of_lt hSmax)
  have hdiv_le_one : S / S_max ≤ 1 := (div_le_one hSmax).mpr hle
  constructor <;> linarith

theorem order_param_pcp_evolution {R dR x Ω dΩ : ℝ → ℝ}
    (hflow : PCPFlow R dR x) (hΩ : ∀ u, HasDerivAt Ω (dΩ u) u) (t : ℝ) :
    HasDerivAt (fun s => Ω (x s)) (-(dΩ (x t) * dR (x t))) t := by
  have hcomp := (hΩ (x t)).comp t (hflow.hasDeriv_x t)
  convert hcomp using 1
  ring

end

end ECIT
