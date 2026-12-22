import Mathlib.Analysis.Calculus.MeanValue
import Mathlib.MeasureTheory.Integral.IntervalIntegral
import ECIT.RelationalTime

/-!
# ECIT — Capa 15: Extensión No-Markoviana con Núcleo de Memoria de Nakajima–Zwanzig (T40–T43)

Formalización de la brecha abierta por `IDEA-020` (`exp18_nonmarkovian_backflow.py`):
bajo acoplamiento fuerte con un baño estructurado (`γ₀ / λ > 0.5`), la evolución reducida
del subsistema `S` viola la divisibilidad CP de GKSL (`γ(t) < 0`, `σ_S(t) = dD/dt > 0`,
medida BLP `N_S > 0`), mientras que el tiempo propio relacional del sistema compuesto
`τ_{S+E}(t)` definido en `RelationalTime.lean` permanece estrictamente monótono.

Resultados principales:
- **Teorema T40 (`blpMeasure_eq_zero_iff`) — Caracterización exacta de la medida BLP:**
  Para flujo local continuo `σ` en `[0, T]` (`T > 0`), `blpMeasure σ T = 0` si y solo si
  `σ(t) ≤ 0` en todo `[0, T]` (conectando el control markoviano `N = 0` con ausencia de reflujo).
- **Teorema T41 (`markovian_limit_monotone_and_zero_blp`, `markovian_gksl_limit_zero_blp`):**
  En el límite markoviano — núcleo de memoria no negativo (`K(u) ≥ 0` para `u ≥ 0`) con
  distinguibilidad `D ≥ 0`, o tasa local GKSL `γ(t) ≥ 0` — la distinguibilidad es
  monótonamente no creciente, `blpMeasure = 0` y se recupera la monotonicidad estricta de
  `RelationalTime.relationalTime`.
- **Teorema T42 (`sign_changing_kernel_neg_integral`, `local_backflow_window_and_pos_blp`,
  `negative_decay_rate_enables_backflow`, `nz_memory_backflow_pos_blp`):**
  Si un núcleo de memoria que cambia de signo induce `memoryKernelIntegral K D t₀ < 0`
  (o una tasa local negativa `γ(t₀) < 0` con `D(t₀) > 0`), existe un subintervalo
  `[a, b] ⊆ [0, T]` (`a < b`) de medida positiva donde `D` crece estrictamente (`D a < D b`)
  y la medida BLP es estrictamente positiva (`blpMeasure > 0`).
- **Teorema T43 (`composite_reduced_separation`, `composite_reduced_separation_nz`) —
  Teorema de Separación Compuesto–Reducido:**
  Incluso cuando el subsistema reducido `S` exhibe reflujo local de información (`N_S > 0`,
  `¬ AntitoneOn D_S [0, T]` y `D_S a < D_S b` en la ventana de reflujo), el tiempo relacional
  compuesto `τ_{S+E}(t) = relationalTime gradSE t` permanece estrictamente monótono
  (`τ_{S+E}(a) < τ_{S+E}(b)`) y acotado (`0 ≤ τ_{S+E}(t) ≤ t`).
-/

namespace ECIT

open MeasureTheory intervalIntegral

noncomputable section

/-- Funcional contextual con núcleo de memoria de Nakajima–Zwanzig:
    `C_mem[K, D](t) = ∫₀ᵗ K(t - s) · D(s) ds`. -/
def memoryKernelIntegral (K D : ℝ → ℝ) (t : ℝ) : ℝ :=
  ∫ s in (0 : ℝ)..t, K (t - s) * D s

/-- Tasa positiva instantánea de reflujo informacional `σ₊(t) = max 0 (σ t)`. -/
def backflowRate (σ : ℝ → ℝ) (t : ℝ) : ℝ :=
  max 0 (σ t)

/-- Medida de no-markovianidad de Breuer–Laine–Piilo (BLP) en `[0, T]`:
    `N(T) = ∫₀ᵀ max(0, σ(t)) dt`, donde `σ(t) = dD/dt` es el flujo local de distinguibilidad. -/
def blpMeasure (σ : ℝ → ℝ) (T : ℝ) : ℝ :=
  ∫ t in (0 : ℝ)..T, backflowRate σ t

/-- Dinámica integro-diferencial de Nakajima–Zwanzig para una trayectoria de
    distinguibilidad `D : ℝ → ℝ` bajo un núcleo de memoria `K : ℝ → ℝ`:
    `dD/dt = - ∫₀ᵗ K(t - s) · D(s) ds`. -/
structure NakajimaZwanzigFlow (K D : ℝ → ℝ) : Prop where
  hasDeriv_D : ∀ t, HasDerivAt D (-(memoryKernelIntegral K D t)) t

/-! ### Teorema T40 — Caracterización exacta de la medida BLP (`N = 0 ↔ σ ≤ 0`) -/

/-- La medida BLP es siempre no negativa para todo horizonte `T ≥ 0`. -/
theorem blpMeasure_nonneg {σ : ℝ → ℝ} {T : ℝ} (hT : 0 ≤ T) :
    0 ≤ blpMeasure σ T := by
  unfold blpMeasure backflowRate
  exact intervalIntegral.integral_nonneg hT (fun t _ => le_max_left 0 (σ t))

/-- Si el flujo local nunca es positivo en `[0, T]`, la medida BLP se anula exactamente. -/
theorem blpMeasure_eq_zero_of_nonpos {σ : ℝ → ℝ} {T : ℝ} (hT : 0 ≤ T)
    (hnonpos : ∀ t ∈ Set.Icc 0 T, σ t ≤ 0) :
    blpMeasure σ T = 0 := by
  unfold blpMeasure backflowRate
  have hEq : Set.EqOn (fun t => max 0 (σ t)) (fun _ => (0 : ℝ)) (Set.uIcc 0 T) := by
    intro t ht
    rw [Set.uIcc_of_le hT] at ht
    exact max_eq_left (hnonpos t ht)
  rw [intervalIntegral.integral_congr hEq]
  simp

/-- Si existe un instante `t₀ ∈ [0, T]` (`T > 0`) con flujo local continuo `σ(t₀) > 0`,
    la medida BLP es estrictamente positiva. -/
theorem blpMeasure_pos_of_exists_pos {σ : ℝ → ℝ} {T : ℝ}
    (hT : 0 < T) (hcont : ContinuousOn σ (Set.Icc 0 T))
    (hpos : ∃ t₀ ∈ Set.Icc 0 T, 0 < σ t₀) :
    0 < blpMeasure σ T := by
  unfold blpMeasure
  have hcont_bf : ContinuousOn (backflowRate σ) (Set.Icc 0 T) :=
    (continuous_const.max continuous_id).comp_continuousOn hcont
  rcases hpos with ⟨t₀, ht₀_mem, ht₀_pos⟩
  exact intervalIntegral.integral_pos hT hcont_bf
    (fun t _ => le_max_left 0 (σ t))
    ⟨t₀, ht₀_mem, lt_max_of_lt_right ht₀_pos⟩

/-- **Teorema T40:** Para un flujo continuo `σ` en `[0, T]` con `T > 0`,
    la medida BLP se anula si y solo si no existe reflujo en ningún punto de `[0, T]`. -/
theorem blpMeasure_eq_zero_iff {σ : ℝ → ℝ} {T : ℝ}
    (hT : 0 < T) (hcont : ContinuousOn σ (Set.Icc 0 T)) :
    blpMeasure σ T = 0 ↔ ∀ t ∈ Set.Icc 0 T, σ t ≤ 0 := by
  constructor
  · intro hzero t₀ ht₀
    by_contra hgt
    push_neg at hgt
    have hpos := blpMeasure_pos_of_exists_pos hT hcont ⟨t₀, ht₀, hgt⟩
    linarith
  · exact blpMeasure_eq_zero_of_nonpos (le_of_lt hT)

/-! ### Teorema T41 — El límite markoviano recupera la monotonicidad y `N = 0` -/

/-- Si el núcleo de memoria es no negativo (`K(u) ≥ 0` para `u ≥ 0`) y `D(s) ≥ 0`
    para `s ≥ 0`, la integral de memoria de Nakajima–Zwanzig es no negativa en todo `t ≥ 0`. -/
theorem nz_nonneg_kernel_integral_nonneg {K D : ℝ → ℝ}
    (hK : ∀ u, 0 ≤ u → 0 ≤ K u) (hD : ∀ s, 0 ≤ s → 0 ≤ D s)
    {t : ℝ} (ht : 0 ≤ t) :
    0 ≤ memoryKernelIntegral K D t := by
  unfold memoryKernelIntegral
  exact intervalIntegral.integral_nonneg ht (fun s hs =>
    mul_nonneg (hK (t - s) (sub_nonneg.mpr hs.2)) (hD s hs.1))

/-- **Teorema T41a (Límite Markoviano de Nakajima–Zwanzig):**
    Bajo un flujo `NakajimaZwanzigFlow K D` con núcleo no negativo (`K ≥ 0` en `[0, ∞)`)
    y distinguibilidad no negativa (`D ≥ 0` en `[0, ∞)`):
    1. `D` es monótonamente no creciente en `[0, ∞)`,
    2. la medida BLP se anula para todo horizonte `T ≥ 0`, y
    3. para todo gradiente emergente continuo, el tiempo relacional `τ(t)` es estrictamente monótono. -/
theorem markovian_limit_monotone_and_zero_blp {K D gradNorm : ℝ → ℝ}
    (hflow : NakajimaZwanzigFlow K D)
    (hK : ∀ u, 0 ≤ u → 0 ≤ K u) (hD : ∀ s, 0 ≤ s → 0 ≤ D s)
    (hgrad : Continuous gradNorm) :
    AntitoneOn D (Set.Ici 0) ∧
      (∀ T, 0 ≤ T → blpMeasure (fun t => -(memoryKernelIntegral K D t)) T = 0) ∧
      StrictMono (relationalTime gradNorm) := by
  refine ⟨?_, ?_, relationalTime_strictMono hgrad⟩
  · intro x hx y hy hxy
    rcases eq_or_lt_of_le hxy with rfl | hlt
    · exact le_rfl
    · have hcont_xy : ContinuousOn D (Set.Icc x y) :=
        fun t _ => (hflow.hasDeriv_D t).continuousAt.continuousWithinAt
      have hderiv_xy : ∀ t ∈ Set.Ioo x y, HasDerivAt D (-(memoryKernelIntegral K D t)) t :=
        fun t _ => hflow.hasDeriv_D t
      rcases exists_hasDerivAt_eq_slope D (fun t => -(memoryKernelIntegral K D t))
          hlt hcont_xy hderiv_xy with ⟨c, hc_mem, hc_eq⟩
      have hc_nonneg : 0 ≤ c := le_trans hx (le_of_lt hc_mem.1)
      have hmem_nonneg : 0 ≤ memoryKernelIntegral K D c :=
        nz_nonneg_kernel_integral_nonneg hK hD hc_nonneg
      have hdiv_nonpos : (D y - D x) / (y - x) ≤ 0 := by linarith
      have hsub_pos : 0 < y - x := sub_pos.mpr hlt
      have hmul := mul_nonpos_of_nonpos_of_nonneg hdiv_nonpos (le_of_lt hsub_pos)
      rw [div_mul_cancel₀ _ (ne_of_gt hsub_pos)] at hmul
      linarith
  · intro T hT
    exact blpMeasure_eq_zero_of_nonpos hT (fun t ht => by
      have hmem := nz_nonneg_kernel_integral_nonneg hK hD ht.1
      linarith)

/-- **Teorema T41b (Límite Markoviano GKSL local en el tiempo):**
    Si `σ(t) = -γ(t) · D(t)` con tasa de decaimiento `γ(t) ≥ 0` y `D(t) ≥ 0` en `[0, T]`,
    entonces la medida BLP es exactamente cero. -/
theorem markovian_gksl_limit_zero_blp {γ D : ℝ → ℝ} {T : ℝ} (hT : 0 ≤ T)
    (hγ : ∀ t ∈ Set.Icc 0 T, 0 ≤ γ t) (hD : ∀ t ∈ Set.Icc 0 T, 0 ≤ D t) :
    blpMeasure (fun t => -(γ t) * D t) T = 0 := by
  exact blpMeasure_eq_zero_of_nonpos hT (fun t ht => by
    have hprod : 0 ≤ γ t * D t := mul_nonneg (hγ t ht) (hD t ht)
    linarith)

/-! ### Teorema T42 — Núcleo que cambia de signo y reflujo local de información -/

/-- **Teorema T42a (Dominancia del lóbulo negativo del núcleo de memoria):**
    Descomponiendo la integral de Nakajima–Zwanzig en un punto de cambio de signo `s_c`,
    si la contribución del lóbulo negativo (`[0, s_c]`) domina en magnitud a la del lóbulo
    positivo (`[s_c, t₀]`), entonces `memoryKernelIntegral K D t₀ < 0`. -/
theorem sign_changing_kernel_neg_integral {K D : ℝ → ℝ} {t₀ s_c : ℝ}
    (hint1 : IntervalIntegrable (fun s => K (t₀ - s) * D s) volume 0 s_c)
    (hint2 : IntervalIntegrable (fun s => K (t₀ - s) * D s) volume s_c t₀)
    (hdom : ∫ s in s_c..t₀, K (t₀ - s) * D s < - ∫ s in (0 : ℝ)..s_c, K (t₀ - s) * D s) :
    memoryKernelIntegral K D t₀ < 0 := by
  unfold memoryKernelIntegral
  have hadd := intervalIntegral.integral_add_adjacent_intervals hint1 hint2
  linarith

/-- **Teorema T42b (Ventana de reflujo de medida positiva y `N > 0`):**
    Si `D` tiene derivada continua `σ` en `[0, T]` (`T > 0`) y existe `t₀ ∈ [0, T]` con
    `σ(t₀) > 0`, entonces:
    1. `0 < blpMeasure σ T`,
    2. existe un subintervalo `[a, b] ⊆ [0, T]` con `a < b` en el que `D` es estrictamente
       creciente (`D a < D b`), y
    3. `D` no es antítona en `[0, T]`. -/
theorem local_backflow_window_and_pos_blp {D σ : ℝ → ℝ} {T : ℝ}
    (hT : 0 < T) (hcont : ContinuousOn σ (Set.Icc 0 T))
    (hD : ∀ t ∈ Set.Icc 0 T, HasDerivAt D (σ t) t)
    (hpos : ∃ t₀ ∈ Set.Icc 0 T, 0 < σ t₀) :
    0 < blpMeasure σ T ∧
      (∃ a b, 0 ≤ a ∧ a < b ∧ b ≤ T ∧ StrictMonoOn D (Set.Icc a b) ∧ D a < D b) ∧
      ¬ AntitoneOn D (Set.Icc 0 T) := by
  have hblp : 0 < blpMeasure σ T := blpMeasure_pos_of_exists_pos hT hcont hpos
  rcases hpos with ⟨t₀, ht₀, hσ₀⟩
  rcases (Metric.continuousWithinAt_iff.mp (hcont t₀ ht₀)) (σ t₀ / 2) (half_pos hσ₀) with
    ⟨δ, hδ_pos, hδ⟩
  have hwindow : ∃ a b, 0 ≤ a ∧ a < b ∧ b ≤ T ∧ ∀ t ∈ Set.Icc a b, 0 < σ t := by
    by_cases ht₀_lt : t₀ < T
    · set r : ℝ := min (δ / 2) (T - t₀)
      have hr_pos : 0 < r := lt_min (half_pos hδ_pos) (sub_pos.mpr ht₀_lt)
      have hr_le1 : r ≤ δ / 2 := min_le_left _ _
      have hr_le2 : r ≤ T - t₀ := min_le_right _ _
      refine ⟨t₀, t₀ + r, ht₀.1, by linarith, by linarith, ?_⟩
      intro t ht
      have ht_mem : t ∈ Set.Icc 0 T := ⟨by linarith [ht₀.1, ht.1], by linarith [ht.2, hr_le2]⟩
      have hdist : dist t t₀ < δ := by
        rw [Real.dist_eq, abs_lt]
        constructor <;> linarith [ht.1, ht.2, hr_le1, hδ_pos]
      have hσ_dist := hδ ht_mem hdist
      rw [Real.dist_eq, abs_lt] at hσ_dist
      linarith
    · have ht₀_eq : t₀ = T := le_antisymm ht₀.2 (not_lt.mp ht₀_lt)
      set r : ℝ := min (δ / 2) T
      have hr_pos : 0 < r := lt_min (half_pos hδ_pos) hT
      have hr_le1 : r ≤ δ / 2 := min_le_left _ _
      have hr_le2 : r ≤ T := min_le_right _ _
      refine ⟨T - r, T, by linarith, by linarith, le_rfl, ?_⟩
      intro t ht
      have ht_mem : t ∈ Set.Icc 0 T := ⟨by linarith [ht.1, hr_le2], ht.2⟩
      have hdist : dist t t₀ < δ := by
        rw [ht₀_eq, Real.dist_eq, abs_lt]
        constructor <;> linarith [ht.1, ht.2, hr_le1, hδ_pos]
      have hσ_dist := hδ ht_mem hdist
      rw [Real.dist_eq, abs_lt] at hσ_dist
      linarith
  rcases hwindow with ⟨a, b, ha0, hab, hbT, hσ_pos⟩
  have hstrict : StrictMonoOn D (Set.Icc a b) := by
    intro x hx y hy hxy
    have hcont_xy : ContinuousOn D (Set.Icc x y) := by
      intro t ht
      have ht' : t ∈ Set.Icc 0 T :=
        ⟨by linarith [ha0, hx.1, ht.1], by linarith [hbT, hy.2, ht.2]⟩
      exact (hD t ht').continuousAt.continuousWithinAt
    have hderiv_xy : ∀ t ∈ Set.Ioo x y, HasDerivAt D (σ t) t := by
      intro t ht
      have ht' : t ∈ Set.Icc 0 T :=
        ⟨by linarith [ha0, hx.1, ht.1], by linarith [hbT, hy.2, ht.2]⟩
      exact hD t ht'
    rcases exists_hasDerivAt_eq_slope D σ hxy hcont_xy hderiv_xy with ⟨c, hc_mem, hc_eq⟩
    have hc_ab : c ∈ Set.Icc a b :=
      ⟨by linarith [hx.1, hc_mem.1], by linarith [hy.2, hc_mem.2]⟩
    have hdiv_pos : 0 < (D y - D x) / (y - x) := hc_eq ▸ hσ_pos c hc_ab
    have hsub_pos : 0 < y - x := sub_pos.mpr hxy
    have hmul := mul_pos hdiv_pos hsub_pos
    rw [div_mul_cancel₀ _ (ne_of_gt hsub_pos)] at hmul
    linarith
  have hDab : D a < D b :=
    hstrict (Set.left_mem_Icc.mpr (le_of_lt hab)) (Set.right_mem_Icc.mpr (le_of_lt hab)) hab
  have hnot_anti : ¬ AntitoneOn D (Set.Icc 0 T) := by
    intro hanti
    have hle := hanti ⟨ha0, le_trans (le_of_lt hab) hbT⟩ ⟨le_trans ha0 (le_of_lt hab), hbT⟩
      (le_of_lt hab)
    linarith
  exact ⟨hblp, ⟨a, b, ha0, hab, hbT, hstrict, hDab⟩, hnot_anti⟩

/-- **Teorema T42c (Tasa local negativa en GKSL activa reflujo y `N > 0`):**
    Si `dD/dt = -γ(t) · D(t)` con `γ` continua en `[0, T]` (`T > 0`) y en algún `t₀ ∈ [0, T]`
    se rompe la divisibilidad (`γ(t₀) < 0`) con distinguibilidad positiva (`D(t₀) > 0`),
    entonces `blpMeasure > 0` y `D` deja de ser monótona decreciente en `[0, T]`. -/
theorem negative_decay_rate_enables_backflow {γ D : ℝ → ℝ} {T : ℝ}
    (hT : 0 < T) (hγ_cont : ContinuousOn γ (Set.Icc 0 T))
    (hD_deriv : ∀ t ∈ Set.Icc 0 T, HasDerivAt D (-(γ t) * D t) t)
    (hneg : ∃ t₀ ∈ Set.Icc 0 T, γ t₀ < 0 ∧ 0 < D t₀) :
    0 < blpMeasure (fun t => -(γ t) * D t) T ∧ ¬ AntitoneOn D (Set.Icc 0 T) := by
  have hD_cont : ContinuousOn D (Set.Icc 0 T) :=
    fun t ht => (hD_deriv t ht).continuousAt.continuousWithinAt
  have hσ_cont : ContinuousOn (fun t => -(γ t) * D t) (Set.Icc 0 T) :=
    hγ_cont.neg.mul hD_cont
  rcases hneg with ⟨t₀, ht₀, hγ_neg, hD_pos⟩
  have hpos : ∃ t₀ ∈ Set.Icc 0 T, 0 < -(γ t₀) * D t₀ :=
    ⟨t₀, ht₀, mul_pos (neg_pos.mpr hγ_neg) hD_pos⟩
  have hres := local_backflow_window_and_pos_blp hT hσ_cont hD_deriv hpos
  exact ⟨hres.1, hres.2.2⟩

/-- **Teorema T42d (Reflujo inducido por núcleo de memoria de Nakajima–Zwanzig):**
    Bajo `NakajimaZwanzigFlow K D`, si la integral de memoria es continua en `[0, T]`
    (`T > 0`) y toma un valor estrictamente negativo en algún `t₀ ∈ [0, T]`, entonces
    `blpMeasure > 0` y `D` viola la monotonicidad decreciente en `[0, T]`. -/
theorem nz_memory_backflow_pos_blp {K D : ℝ → ℝ} {T : ℝ}
    (hT : 0 < T) (hflow : NakajimaZwanzigFlow K D)
    (hcont_mem : ContinuousOn (memoryKernelIntegral K D) (Set.Icc 0 T))
    (hneg : ∃ t₀ ∈ Set.Icc 0 T, memoryKernelIntegral K D t₀ < 0) :
    0 < blpMeasure (fun t => -(memoryKernelIntegral K D t)) T ∧
      ¬ AntitoneOn D (Set.Icc 0 T) := by
  rcases hneg with ⟨t₀, ht₀, hmem_neg⟩
  have hres := local_backflow_window_and_pos_blp hT hcont_mem.neg
    (fun t _ => hflow.hasDeriv_D t) ⟨t₀, ht₀, neg_pos.mpr hmem_neg⟩
  exact ⟨hres.1, hres.2.2⟩

/-! ### Teorema T43 — Teorema de Separación Compuesto–Reducido (`τ_{S+E}` vs `σ_S`) -/

/-- **Teorema T43 (Separación Compuesto–Reducido):**
    Incluso cuando el subsistema reducido `S` experimenta reflujo local de información
    (`σ_S(t₀) > 0` en `[0, T]`, `T > 0`), provocando `blpMeasure σ_S T > 0` y crecimiento
    local de distinguibilidad `D_S a < D_S b` en una ventana `[a, b] ⊆ [0, T]`, el tiempo
    propio relacional del sistema dilatado compuesto `τ_{S+E}(t) = relationalTime gradSE t`
    permanece estrictamente monótono (`τ_{S+E}(a) < τ_{S+E}(b)`) y acotado
    (`0 ≤ τ_{S+E}(t) ≤ t` para todo `t ≥ 0`). -/
theorem composite_reduced_separation {gradSE D_S σ_S : ℝ → ℝ} {T : ℝ}
    (hT : 0 < T) (hgrad : Continuous gradSE)
    (hcont_σ : ContinuousOn σ_S (Set.Icc 0 T))
    (hD_S : ∀ t ∈ Set.Icc 0 T, HasDerivAt D_S (σ_S t) t)
    (hbackflow : ∃ t₀ ∈ Set.Icc 0 T, 0 < σ_S t₀) :
    0 < blpMeasure σ_S T ∧
      (∃ a b, 0 ≤ a ∧ a < b ∧ b ≤ T ∧
        D_S a < D_S b ∧ relationalTime gradSE a < relationalTime gradSE b) ∧
      ¬ AntitoneOn D_S (Set.Icc 0 T) ∧
      StrictMono (relationalTime gradSE) ∧
      (∀ t, 0 ≤ t → 0 ≤ relationalTime gradSE t ∧ relationalTime gradSE t ≤ t) := by
  have htau_mono : StrictMono (relationalTime gradSE) := relationalTime_strictMono hgrad
  have hred := local_backflow_window_and_pos_blp hT hcont_σ hD_S hbackflow
  rcases hred.2.1 with ⟨a, b, ha0, hab, hbT, _, hDab⟩
  refine ⟨hred.1, ⟨a, b, ha0, hab, hbT, hDab, htau_mono hab⟩, hred.2.2, htau_mono, ?_⟩
  intro t ht
  exact relationalTime_bounds hgrad ht

/-- **Teorema T43b (Separación Compuesto–Reducido para flujos de Nakajima–Zwanzig):**
    Especialización directa de T43 al operador con núcleo de memoria `memoryKernelIntegral`. -/
theorem composite_reduced_separation_nz {gradSE K D_S : ℝ → ℝ} {T : ℝ}
    (hT : 0 < T) (hgrad : Continuous gradSE)
    (hflow : NakajimaZwanzigFlow K D_S)
    (hcont_mem : ContinuousOn (memoryKernelIntegral K D_S) (Set.Icc 0 T))
    (hneg : ∃ t₀ ∈ Set.Icc 0 T, memoryKernelIntegral K D_S t₀ < 0) :
    0 < blpMeasure (fun t => -(memoryKernelIntegral K D_S t)) T ∧
      (∃ a b, 0 ≤ a ∧ a < b ∧ b ≤ T ∧
        D_S a < D_S b ∧ relationalTime gradSE a < relationalTime gradSE b) ∧
      ¬ AntitoneOn D_S (Set.Icc 0 T) ∧
      StrictMono (relationalTime gradSE) ∧
      (∀ t, 0 ≤ t → 0 ≤ relationalTime gradSE t ∧ relationalTime gradSE t ≤ t) := by
  rcases hneg with ⟨t₀, ht₀, hmem_neg⟩
  exact composite_reduced_separation hT hgrad hcont_mem.neg
    (fun t _ => hflow.hasDeriv_D t) ⟨t₀, ht₀, neg_pos.mpr hmem_neg⟩

end

end ECIT
