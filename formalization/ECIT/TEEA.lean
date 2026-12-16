import ECIT.Persistence

/-!
# ECIT — Capa 4B + Capa 7: Núcleo Formal del Enfoque TEEA y Destilación Ontológica

Formalización de los criterios epistémicos de `theory/teea/teea.md` (v2.0):
- Veracidad relacional (`IsRelationallyTrue`): `ℛ_epist(x) < θ`.
- Singularidad informacional / falsedad (`IsInformationalSingularity`): `lim_{t → ∞} ℛ_epist(t) = ∞`.
- Teorema T9 (`truth_singularity_disjoint`): exclusión lógica entre veracidad persistente y
  singularidad informacional.
- Teorema T10 (`trans_substrate_truth_invariance` — Axioma ARS): toda traducción entre sustratos
  que preserva el funcional epistémico preserva la veracidad relacional (y es cerrada por composición).
- Teorema T11 (`holographic_bound_strengthening` — AUH epistémico): reducir la tensión contextual
  en la frontera `ℱ(C_∂V)` fortalece la cota inferior holográfica de información `ℐ(∂V)`.
- Teorema T19 (`cultural_gauge_invariance_preserves_truth`): una invariancia que sobrevive al grupo
  de transformaciones culturales `𝒢_cult` preserva su veracidad relacional en todo encuadre.
- Teorema T20 (`holographic_ood_collapse_rules_out_ontological`): si existe una deformación de
  frontera fuera de distribución (OOD) donde la tensión contextual viola el AUH, la representación
  queda descartada como núcleo ontológico (se revela como memoria/convención cultural frágil).
- Teorema T21 (`vertical_propagation_singularity`): si una perturbación propaga una cota inferior
  divergente hacia niveles acoplados de la jerarquía MRU, el sistema acoplado también colapsa a
  una singularidad informacional.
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

/-! ### Capa 7 (IDEA-002) — Destilación Ontológica del Bagaje Cultural (T19–T21) -/

/-- Invariancia bajo un grupo/familia de transformaciones culturales `act : G → X → X`:
    el funcional epistémico `ℛ_epist` no cambia al variar el encuadre cultural. -/
def IsCulturallyInvariant {G X : Type*} (act : G → X → X) (R_epist : X → ℝ) (x : X) : Prop :=
  ∀ g : G, R_epist (act g x) = R_epist x

/-- Teorema T19 (Filtro de Gauge Cultural): si una afirmación es culturalmente invariante y
    relacionalmente verdadera, conserva su veracidad bajo toda transformación de `𝒢_cult`. -/
theorem cultural_gauge_invariance_preserves_truth {G X : Type*}
    {act : G → X → X} {R_epist : X → ℝ} {θ : ℝ} {x : X}
    (hInv : IsCulturallyInvariant act R_epist x)
    (hTrue : IsRelationallyTrue R_epist θ x) :
    ∀ g : G, IsRelationallyTrue R_epist θ (act g x) := by
  intro g
  unfold IsRelationallyTrue at *
  rw [hInv g]
  exact hTrue

/-- Estabilidad holográfica bajo una familia de deformaciones de frontera OOD `b ∈ B`. -/
def IsHolographicallyStable {B : Type*} (I_b S_b β : ℝ) (F_ood : B → ℝ) : Prop :=
  ∀ b : B, SatisfiesAUH I_b S_b β (F_ood b)

/-- Candidato a núcleo ontológico `I_ont`: supera simultáneamente el filtro de gauge cultural,
    la veracidad relacional y la estabilidad holográfica OOD. -/
def IsOntologicalCandidate {G X B : Type*}
    (act : G → X → X) (R_epist : X → ℝ) (θ I_b S_b β : ℝ)
    (F_ood : B → ℝ) (x : X) : Prop :=
  IsCulturallyInvariant act R_epist x ∧
    IsRelationallyTrue R_epist θ x ∧
    IsHolographicallyStable I_b S_b β F_ood

/-- Teorema T20 (Colapso Holográfico OOD): si existe una deformación de frontera `b₀` donde se
    viola la desigualdad holográfica (`I_b < S_b - β · F_ood b₀`), la afirmación no puede ser un
    núcleo ontológico estable (se identifica como memorización o convención cultural frágil). -/
theorem holographic_ood_collapse_rules_out_ontological {G X B : Type*}
    {act : G → X → X} {R_epist : X → ℝ} {θ I_b S_b β : ℝ}
    {F_ood : B → ℝ} {x : X}
    (hFail : ∃ b₀ : B, I_b < S_b - β * F_ood b₀) :
    ¬ IsOntologicalCandidate act R_epist θ I_b S_b β F_ood x := by
  intro hOnt
  rcases hFail with ⟨b₀, hb₀⟩
  have hAUH : SatisfiesAUH I_b S_b β (F_ood b₀) := hOnt.2.2 b₀
  unfold SatisfiesAUH at hAUH
  linarith

/-- Teorema T21 (Resonancia Vertical de Contradicciones en MRU): si una contradicción en un nivel
    base diverge a singularidad informacional y acota inferiormente la tensión del nivel acoplado,
    la singularidad se propaga verticalmente al sistema acoplado. -/
theorem vertical_propagation_singularity {R_base R_coupled : ℝ → ℝ}
    (hMono : ∀ t : ℝ, R_base t ≤ R_coupled t)
    (hSing : IsInformationalSingularity R_base) :
    IsInformationalSingularity R_coupled := by
  unfold IsInformationalSingularity at *
  rw [tendsto_atTop] at *
  intro M
  rcases eventually_atTop.mp (hSing M) with ⟨N, hN⟩
  exact eventually_atTop.mpr ⟨N, fun t ht => le_trans (hN t ht) (hMono t)⟩

end

end ECIT
