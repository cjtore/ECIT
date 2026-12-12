import ECIT.Persistence

/-!
# ECIT — Capa 4B: Núcleo Formal del Enfoque TEEA

Formalización de los criterios epistémicos de `theory/teea/teea.md`:
- Veracidad relacional (`IsRelationallyTrue`): `ℛ_epist(x) < θ`.
- Singularidad informacional / falsedad (`IsInformationalSingularity`): `lim_{t → ∞} ℛ_epist(t) = ∞`.
- Teorema T9 (`truth_singularity_disjoint`): exclusión lógica entre veracidad persistente y
  singularidad informacional.
- Teorema T10 (`trans_substrate_truth_invariance` — Axioma ARS): toda traducción entre sustratos
  que preserva el funcional epistémico preserva la veracidad relacional (y es cerrada por composición).
- Teorema T11 (`holographic_bound_strengthening` — AUH epistémico): reducir la tensión contextual
  en la frontera `ℱ(C_∂V)` fortalece la cota inferior holográfica de información `ℐ(∂V)`.
-/

namespace ECIT

noncomputable section

open Filter

/-- Criterio de veracidad relacional (TEEA, Sec. 3): `ℛ_epist(x) < θ`. -/
def IsRelationallyTrue {X : Type*} (R_epist : X → ℝ) (θ : ℝ) (x : X) : Prop :=
  R_epist x < θ

/-- Criterio de falsedad como singularidad informacional: divergencia `ℛ_epist(t) → +∞`. -/
def IsInformationalSingularity (R_traj : ℝ → ℝ) : Prop :=
  Tendsto R_traj atTop atTop

/-! ### Teorema T9 — Exclusión entre veracidad persistente y singularidad informacional -/

theorem truth_singularity_disjoint {R_traj : ℝ → ℝ} {θ : ℝ}
    (hTrueAll : ∀ t : ℝ, IsRelationallyTrue R_traj θ t)
    (hSing : IsInformationalSingularity R_traj) : False := by
  have hev : ∀ᶠ t in atTop, θ ≤ R_traj t := tendsto_atTop.mp hSing θ
  rcases eventually_atTop.mp hev with ⟨N, hN⟩
  have hge : θ ≤ R_traj N := hN N (le_refl N)
  have hlt : R_traj N < θ := hTrueAll N
  linarith

/-! ### Teorema T10 — Resiliencia Simétrica Trans-Sustrato (ARS) -/

/-- Un morfismo de sustrato `f : S₁ → S₂` que preserva el funcional epistémico `ℛ`. -/
structure SubstrateIsometry (S₁ S₂ : Type*) (R₁ : S₁ → ℝ) (R₂ : S₂ → ℝ) where
  toFun : S₁ → S₂
  preserves_R : ∀ x, R₂ (toFun x) = R₁ x

/-- La veracidad relacional es estrictamente invariante bajo cambios de sustrato isométricos. -/
theorem trans_substrate_truth_invariance {S₁ S₂ : Type*}
    {R₁ : S₁ → ℝ} {R₂ : S₂ → ℝ}
    (iso : SubstrateIsometry S₁ S₂ R₁ R₂) (θ : ℝ) (x : S₁) :
    IsRelationallyTrue R₂ θ (iso.toFun x) ↔ IsRelationallyTrue R₁ θ x := by
  unfold IsRelationallyTrue
  rw [iso.preserves_R x]

/-- La composición de dos cambios de sustrato isométricos vuelve a preservar `ℛ` y la veracidad. -/
def SubstrateIsometry.comp {S₁ S₂ S₃ : Type*}
    {R₁ : S₁ → ℝ} {R₂ : S₂ → ℝ} {R₃ : S₃ → ℝ}
    (g : SubstrateIsometry S₂ S₃ R₂ R₃)
    (f : SubstrateIsometry S₁ S₂ R₁ R₂) :
    SubstrateIsometry S₁ S₃ R₁ R₃ where
  toFun := fun x => g.toFun (f.toFun x)
  preserves_R := fun x => by rw [g.preserves_R, f.preserves_R]

/-! ### Teorema T11 — Criterio Holográfico Epistémico (AUH) -/

/-- Desigualdad holográfica epistémica: `ℐ(∂V) ≥ 𝒮(V) - β · ℱ(C_∂V)`. -/
def SatisfiesAUH (I_boundary S_bulk β F_ctx : ℝ) : Prop :=
  S_bulk - β * F_ctx ≤ I_boundary

/-- Si `β ≥ 0` y se reduce la tensión contextual en la frontera (`F₂ ≤ F₁`), entonces
    satisfacer el AUH con `F₂` implica automáticamente satisfacerlo con `F₁` (cota más estricta). -/
theorem holographic_bound_strengthening {I_boundary S_bulk β F₁ F₂ : ℝ}
    (hβ : 0 ≤ β) (hF : F₂ ≤ F₁)
    (hAUH₂ : SatisfiesAUH I_boundary S_bulk β F₂) :
    SatisfiesAUH I_boundary S_bulk β F₁ := by
  unfold SatisfiesAUH at *
  have hmul : β * F₂ ≤ β * F₁ := mul_le_mul_of_nonneg_left hF hβ
  linarith

end

end ECIT
