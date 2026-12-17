import ECIT.Persistence

/-!
# ECIT — Capa 9 (IDEA-006): Calibración Exacta, Adimensionalización y Ablación de ℛ(t)

Formalización de las propiedades estructurales de los pesos `(α, β, γ)` en el funcional
de costo relacional `ℛ(t) = α ‖δI/δC‖² + β S(C|I) + γ ∫ (E_obs - E_ICE)² ds`:

- Teorema T26 (`einstein_fluctuation_dissipation_constraint`): en la calibración de
  termodinámica estocástica (Ginzburg–Landau + Onsager–Machlup) con `β = k_B T > 0` y
  `γ = μ / (4 k_B T)`, los pesos quedan acoplados por la ligadura exacta de
  fluctuación-disipación de Einstein `β · γ = μ / 4`, independiente de la temperatura `T`.
- Teorema T27 (`dimensionless_persistence_scale_invariance`): al normalizar cada término
  de `ℛ(t)` por escalas basales positivas `(r₀, s₀, e₀)`, un reescalado simultáneo de
  unidades `(c₁, c₂, c₃ > 0)` deja estrictamente invariante el funcional adimensional `ℛ̃`.
- Teorema T28 (`ablation_alpha_strict_lt`, `ablation_beta_strict_lt`,
  `ablation_gamma_strict_lt`): suprimir cualquier peso activo (`α`, `β` o `γ`) reduce
  estrictamente el valor del funcional cuando su observable correspondiente es no nulo.
-/

namespace ECIT

noncomputable section

/-- Forma algebraica del funcional de persistencia contextual `ℛ` evaluado sobre
    rigidez `rig`, entropía `ent` e integral de error emergente `errInt`. -/
def persistenceVal (w : PersistenceWeights) (rig ent errInt : ℝ) : ℝ :=
  w.α * rig ^ 2 + w.β * ent + w.γ * errInt

/-- Equivalencia exacta con `persistenceFunctional` de `ECIT/Persistence.lean`. -/
theorem persistenceFunctional_eq_val (w : PersistenceWeights)
    (rig ent : ℝ) (eObs eIce : ℝ → ℝ) (t₀ t : ℝ) :
    persistenceFunctional w rig ent eObs eIce t₀ t =
      persistenceVal w rig ent (∫ s in t₀..t, (eObs s - eIce s) ^ 2) := rfl

/-! ### Teorema T26 — Ligadura de fluctuación-disipación de Einstein (`β · γ = μ / 4`) -/

/-- Calibración estocástica de Onsager–Machlup: `α = κ / 2`, `β = kBT`, `γ = μ / (4 kBT)`. -/
def onsagerMachlupWeights (κ μ kBT : ℝ) (hκ : 0 ≤ κ) (hμ : 0 ≤ μ) (hT : 0 < kBT) :
    PersistenceWeights where
  α := κ / 2
  β := kBT
  γ := μ / (4 * kBT)
  hα := by linarith
  hβ := le_of_lt hT
  hγ := div_nonneg hμ (by linarith)

theorem einstein_fluctuation_dissipation_constraint (κ μ kBT : ℝ)
    (hκ : 0 ≤ κ) (hμ : 0 ≤ μ) (hT : 0 < kBT) :
    let w := onsagerMachlupWeights κ μ kBT hκ hμ hT
    w.β * w.γ = μ / 4 := by
  dsimp only [onsagerMachlupWeights]
  have hne : kBT ≠ 0 := ne_of_gt hT
  calc kBT * (μ / (4 * kBT))
      = (kBT * μ) / (kBT * 4) := by rw [← mul_div_assoc, mul_comm 4 kBT]
    _ = μ / 4 := mul_div_mul_left μ 4 hne

/-! ### Teorema T27 — Invariancia de escala del funcional adimensional `ℛ̃` -/

/-- Funcional adimensional `ℛ̃` normalizado por escalas basales `(r₀, s₀, e₀)`. -/
def dimensionlessPersistence (w : PersistenceWeights)
    (rig ent errInt r₀ s₀ e₀ : ℝ) : ℝ :=
  w.α * (rig / r₀) ^ 2 + w.β * (ent / s₀) + w.γ * (errInt / e₀)

theorem dimensionless_persistence_scale_invariance (w : PersistenceWeights)
    (rig ent errInt r₀ s₀ e₀ c₁ c₂ c₃ : ℝ)
    (hc₁ : c₁ ≠ 0) (hc₂ : c₂ ≠ 0) (hc₃ : c₃ ≠ 0) :
    dimensionlessPersistence w (c₁ * rig) (c₂ * ent) (c₃ * errInt) (c₁ * r₀) (c₂ * s₀) (c₃ * e₀) =
      dimensionlessPersistence w rig ent errInt r₀ s₀ e₀ := by
  unfold dimensionlessPersistence
  rw [mul_div_mul_left rig r₀ hc₁, mul_div_mul_left ent s₀ hc₂, mul_div_mul_left errInt e₀ hc₃]

/-! ### Teorema T28 — No redundancia por ablación de cada término activo -/

theorem ablation_alpha_strict_lt (w : PersistenceWeights) (rig ent errInt : ℝ)
    (hα : 0 < w.α) (hrig : rig ≠ 0) :
    w.β * ent + w.γ * errInt < persistenceVal w rig ent errInt := by
  unfold persistenceVal
  have hpos : 0 < w.α * rig ^ 2 := mul_pos hα (sq_pos_of_ne_zero hrig)
  linarith

theorem ablation_beta_strict_lt (w : PersistenceWeights) (rig ent errInt : ℝ)
    (hβ : 0 < w.β) (hent : 0 < ent) :
    w.α * rig ^ 2 + w.γ * errInt < persistenceVal w rig ent errInt := by
  unfold persistenceVal
  have hpos : 0 < w.β * ent := mul_pos hβ hent
  linarith

theorem ablation_gamma_strict_lt (w : PersistenceWeights) (rig ent errInt : ℝ)
    (hγ : 0 < w.γ) (herr : 0 < errInt) :
    w.α * rig ^ 2 + w.β * ent < persistenceVal w rig ent errInt := by
  unfold persistenceVal
  have hpos : 0 < w.γ * errInt := mul_pos hγ herr
  linarith

end

end ECIT
