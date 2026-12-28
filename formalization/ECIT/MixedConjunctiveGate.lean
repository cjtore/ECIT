import Mathlib.Data.Real.Basic
import Mathlib.Tactic
import ECIT.PrimaryAxioms

/-!
# ECIT — Capa 18: Compuerta Conjuntiva Mixta por Carencia y Presencia (AX:MCG / T57–T61)

Formalización en Lean 4 del principio bi-dominio `MECH-CAND-005` → `AX:MCG`
(Compuerta Conjuntiva Mixta por Carencia y Presencia / `C_min` Invertido),
respaldado en dos dominios biofísicos PDE independientes:
- `exp11` (`DIC` — agregación multicelular en *Dictyostelium discoideum*, inanición
  `BIO-N0 < 0.25` acoplada en conjunción con película hídrica / relevo cAMP difusivo
  `HYD-N2 > 0.16`).
- `exp29` (`IMM` — enjambre de neutrófilos ante lesión estéril, déficit metabólico
  `N < N_crit = 0.32` acoplado en conjunción con quimioatrayente difusivo LTB4
  `L > L_crit = 0.28`, donde `AND` logra `FPR = 0.0%` en tejido sano vs `OR` con
  `FPR = 100.0%`, brecha `+100.0 pp`).

Una compuerta conjuntiva mixta (`MixedConjunctiveGate`) combina un canal antítono de
carencia/integridad `g_def(N) ∈ [0, 1]` (activo cuando `N < N_crit`, suprimido cuando
`N ≥ N_crit`) con un canal monótono de señal difusiva `g_sig(L) ∈ [0, 1]` (activo cuando
`L > L_crit`, suprimido cuando `L ≤ L_crit`), mediante el acoplamiento conjuntivo
`G_AND(N, L) = g_def(N) · g_sig(L)` y su contraparte disyuntiva probabilística
`G_OR(N, L) = g_def(N) + g_sig(L) - g_def(N) · g_sig(L)`.

Resultados principales:
- **T57a (`healthy_tissue_suppression`)**: si `N ≥ N_crit` (tejido sano, sin importar
  cuán grande sea `L`), la compuerta conjuntiva queda estrictamente acotada bajo el umbral
  de activación (`G_AND(N, L) ≤ ε_off < θ_act`).
- **T57b (`zero_signal_suppression`)**: si `L ≤ L_crit` (sin señal o difusión nula, sin
  importar cuán severa sea la carencia `N`), la compuerta conjuntiva queda estrictamente
  acotada bajo el umbral de activación (`G_AND(N, L) ≤ ε_off < θ_act`).
- **T58 (`conjunctive_eliminates_false_alarm`)**: separación estricta `AND` vs `OR` en
  todo estado sano con señal supra-umbral (`N > N_crit ∧ L > L_crit`): `G_OR` dispara
  falsa alarma (`θ_act < G_OR(N, L)`) mientras `G_AND` la suprime (`G_AND(N, L) < θ_act`),
  con brecha mínima `α_on - ε_off`.
- **T59 (`inverted_cmin_duality_iso`)**: bajo la involución inversora de orden
  `Ñ = N_max - N` (mapa de déficit), la compuerta mixta `(N < N_crit) ∧ (L > L_crit)` es
  formalmente isomorfa a una compuerta conjuntiva positiva estándar
  `(Ñ > Ñ_crit) ∧ (L > L_crit)` y el canal `g_def` dualizado deviene monótono, probando
  que el `C_min` invertido es un dual exacto del umbral contextual conjuntivo de ECIT.
- **T60 (`mixed_quadrant_activation`)**: caracterización exacta (`θ_act < G_AND(N, L) ↔
  N < N_crit ∧ L > L_crit`), existencia no vacía de activación estricta en el cuadrante
  mixto positivo y dominancia estricta sobre los tres cuadrantes inactivos.
- **T61 (`mcg_apc_local_limit_bridge`)**: puente con Capa 12 (`PrimaryAxioms` / `AX:APC`,
  `apc_classical_local_limit`), mostrando que en el límite causal local el flujo multipolar
  con monopolo `M 0 = G_AND(N, L) · Φ` se suprime bajo ablación de carencia o señal y solo
  supera el umbral colectivo `θ_act · Φ` en el cuadrante mixto activo.
-/

namespace ECIT

open scoped BigOperators

noncomputable section

/-- Estructura explícita de una Compuerta Conjuntiva Mixta por Carencia y Presencia
    (`AX:MCG`). Todas las hipótesis de régimen, monotonía y separación de umbrales son
    explícitas. -/
structure MixedConjunctiveGate where
  /-- Umbral crítico de integridad/recurso `N_crit > 0` (debajo hay carencia). -/
  N_crit : ℝ
  /-- Umbral crítico de señal difusiva `L_crit > 0` (encima hay señal activa). -/
  L_crit : ℝ
  /-- Escala superior de integridad `N_max > N_crit` para el mapa de déficit `Ñ = N_max - N`. -/
  N_max : ℝ
  /-- Cota superior de fuga basal cuando un canal está apagado (`0 ≤ ε_off`). -/
  ε_off : ℝ
  /-- Cota inferior de activación garantizada cuando un canal está encendido (`0 < α_on ≤ 1`). -/
  α_on : ℝ
  /-- Umbral colectivo de disparo de la compuerta (`ε_off < θ_act < α_on²`). -/
  θ_act : ℝ
  /-- Canal de carencia/integridad `g_def(N) ∈ [0, 1]`, antítono en `N`. -/
  g_def : ℝ → ℝ
  /-- Canal de señal difusiva `g_sig(L) ∈ [0, 1]`, monótono en `L`. -/
  g_sig : ℝ → ℝ
  hN_crit_pos : 0 < N_crit
  hL_crit_pos : 0 < L_crit
  hN_max_gt : N_crit < N_max
  hε_nonneg : 0 ≤ ε_off
  hα_pos : 0 < α_on
  hα_le_one : α_on ≤ 1
  hθ_gt_off : ε_off < θ_act
  hθ_lt_on : θ_act < α_on ^ 2
  hg_def_bounds : ∀ N, 0 ≤ g_def N ∧ g_def N ≤ 1
  hg_sig_bounds : ∀ L, 0 ≤ g_sig L ∧ g_sig L ≤ 1
  hg_def_antitone : Antitone g_def
  hg_sig_monotone : Monotone g_sig
  hg_def_off : ∀ N, N_crit ≤ N → g_def N ≤ ε_off
  hg_def_on : ∀ N, N < N_crit → α_on ≤ g_def N
  hg_sig_off : ∀ L, L ≤ L_crit → g_sig L ≤ ε_off
  hg_sig_on : ∀ L, L_crit < L → α_on ≤ g_sig L

/-- Compuerta conjuntiva continua `G_AND(N, L) = g_def(N) · g_sig(L)`. -/
def mcgAnd (G : MixedConjunctiveGate) (N L : ℝ) : ℝ :=
  G.g_def N * G.g_sig L

/-- Compuerta disyuntiva/aditiva probabilística `G_OR(N, L) = g_def(N) + g_sig(L) - g_def(N) · g_sig(L)`. -/
def mcgOr (G : MixedConjunctiveGate) (N L : ℝ) : ℝ :=
  G.g_def N + G.g_sig L - G.g_def N * G.g_sig L

/-- Versión discreta de umbral de la compuerta conjuntiva mixta:
    `(N < N_crit) ∧ (L > L_crit)`. -/
def mcgDiscreteAnd (G : MixedConjunctiveGate) (N L : ℝ) : Prop :=
  N < G.N_crit ∧ G.L_crit < L

/-- Versión discreta de umbral de la compuerta disyuntiva mixta:
    `(N < N_crit) ∨ (L > L_crit)`. -/
def mcgDiscreteOr (G : MixedConjunctiveGate) (N L : ℝ) : Prop :=
  N < G.N_crit ∨ G.L_crit < L

/-- Compuerta conjuntiva positiva estándar de ECIT sobre dos canales supra-umbral:
    `(x > x_crit) ∧ (y > y_crit)`. -/
def standardConjunctiveGate (x_crit y_crit x y : ℝ) : Prop :=
  x_crit < x ∧ y_crit < y

/-- Involución inversora de orden (mapa de déficit): `Ñ = N_max - N`. -/
def deficitMap (N_max N : ℝ) : ℝ :=
  N_max - N

/-- Umbral dual de déficit: `Ñ_crit = N_max - N_crit`. -/
def deficitCrit (N_max N_crit : ℝ) : ℝ :=
  N_max - N_crit

/-- Canal de carencia dualizado en la coordenada de déficit `Ñ`:
    `g̃_def(Ñ) = g_def(N_max - Ñ)`. -/
def dualDeficitChannel (G : MixedConjunctiveGate) (Nd : ℝ) : ℝ :=
  G.g_def (deficitMap G.N_max Nd)

/-! ### Lemas auxiliares algebraicos -/

lemma mcgAnd_nonneg (G : MixedConjunctiveGate) (N L : ℝ) :
    0 ≤ mcgAnd G N L := by
  unfold mcgAnd
  exact mul_nonneg (G.hg_def_bounds N).1 (G.hg_sig_bounds L).1

lemma mcgAnd_le_one (G : MixedConjunctiveGate) (N L : ℝ) :
    mcgAnd G N L ≤ 1 := by
  unfold mcgAnd
  have h1 := G.hg_def_bounds N
  have h2 := G.hg_sig_bounds L
  nlinarith

lemma mcgOr_ge_sig (G : MixedConjunctiveGate) (N L : ℝ) :
    G.g_sig L ≤ mcgOr G N L := by
  unfold mcgOr
  have h1 := G.hg_def_bounds N
  have h2 := G.hg_sig_bounds L
  nlinarith

lemma mcgOr_le_one (G : MixedConjunctiveGate) (N L : ℝ) :
    mcgOr G N L ≤ 1 := by
  unfold mcgOr
  have h1 := G.hg_def_bounds N
  have h2 := G.hg_sig_bounds L
  nlinarith

lemma mcg_alpha_sq_le_alpha (G : MixedConjunctiveGate) :
    G.α_on ^ 2 ≤ G.α_on := by
  nlinarith [G.hα_pos, G.hα_le_one]

/-! ### Teoremas principales de la Capa 18 (T57–T61) -/

/-- **Teorema T57a (`healthy_tissue_suppression`):**
    Necesidad del canal de carencia / colapso en ablación de tejido sano: si `N ≥ N_crit`
    (sin importar cuán grande sea la señal difusiva `L`), la compuerta conjuntiva queda
    acotada por la fuga basal `ε_off`, estrictamente por debajo del umbral de disparo
    `θ_act`, y la compuerta discreta permanece inactiva. -/
theorem healthy_tissue_suppression (G : MixedConjunctiveGate) {N : ℝ} (L : ℝ)
    (hN : G.N_crit ≤ N) :
    mcgAnd G N L ≤ G.ε_off ∧ mcgAnd G N L < G.θ_act ∧ ¬ mcgDiscreteAnd G N L := by
  have hdef_le : G.g_def N ≤ G.ε_off := G.hg_def_off N hN
  have hdef_nonneg : 0 ≤ G.g_def N := (G.hg_def_bounds N).1
  have hsig_bounds := G.hg_sig_bounds L
  have hle : mcgAnd G N L ≤ G.ε_off := by
    unfold mcgAnd
    nlinarith [G.hε_nonneg]
  refine ⟨hle, lt_of_le_of_lt hle G.hθ_gt_off, ?_⟩
  intro hdisc
  linarith [hdisc.1]

/-- **Teorema T57b (`zero_signal_suppression`):**
    Necesidad del canal de señal difusiva / colapso en ablación de señal o difusión nula:
    si `L ≤ L_crit` (en particular `L = 0`, sin importar cuán severa sea la carencia `N`),
    la compuerta conjuntiva queda acotada por `ε_off`, estrictamente por debajo de `θ_act`,
    y la compuerta discreta permanece inactiva. -/
theorem zero_signal_suppression (G : MixedConjunctiveGate) (N : ℝ) {L : ℝ}
    (hL : L ≤ G.L_crit) :
    mcgAnd G N L ≤ G.ε_off ∧ mcgAnd G N L < G.θ_act ∧ ¬ mcgDiscreteAnd G N L := by
  have hsig_le : G.g_sig L ≤ G.ε_off := G.hg_sig_off L hL
  have hsig_nonneg : 0 ≤ G.g_sig L := (G.hg_sig_bounds L).1
  have hdef_bounds := G.hg_def_bounds N
  have hle : mcgAnd G N L ≤ G.ε_off := by
    unfold mcgAnd
    nlinarith [G.hε_nonneg]
  refine ⟨hle, lt_of_le_of_lt hle G.hθ_gt_off, ?_⟩
  intro hdisc
  linarith [hdisc.2]

/-- **Teorema T58 (`conjunctive_eliminates_false_alarm`):**
    Separación estricta `AND` vs `OR` en tejido sano con señal supra-umbral
    (`N > N_crit ∧ L > L_crit`): la compuerta disyuntiva `G_OR` dispara falsa alarma
    (`θ_act < G_OR(N, L)` y `mcgDiscreteOr`), mientras la compuerta conjuntiva `G_AND` la
    suprime estrictamente (`G_AND(N, L) < θ_act` y `¬ mcgDiscreteAnd`), garantizando una
    brecha cuantitativa no nula `α_on - ε_off ≤ G_OR(N, L) - G_AND(N, L)`. Formaliza la
    brecha `+100.0 pp` de FPR observada en `exp29`. -/
theorem conjunctive_eliminates_false_alarm (G : MixedConjunctiveGate) {N L : ℝ}
    (hN : G.N_crit < N) (hL : G.L_crit < L) :
    mcgAnd G N L < G.θ_act ∧
      G.θ_act < mcgOr G N L ∧
      G.α_on - G.ε_off ≤ mcgOr G N L - mcgAnd G N L ∧
      ¬ mcgDiscreteAnd G N L ∧
      mcgDiscreteOr G N L := by
  have hsup := healthy_tissue_suppression G L (le_of_lt hN)
  have hsig_on : G.α_on ≤ G.g_sig L := G.hg_sig_on L hL
  have hor_ge : G.α_on ≤ mcgOr G N L := le_trans hsig_on (mcgOr_ge_sig G N L)
  have hθ_lt_α : G.θ_act < G.α_on := lt_of_lt_of_le G.hθ_lt_on (mcg_alpha_sq_le_alpha G)
  refine ⟨hsup.2.1, lt_of_lt_of_le hθ_lt_α hor_ge, ?_, hsup.2.2, Or.inr hL⟩
  linarith [hsup.1, hor_ge]

/-- **Teorema T59 (`inverted_cmin_duality_iso`):**
    Dualidad de polaridad del `C_min` invertido: bajo la involución inversora de orden
    `Ñ = N_max - N` (mapa de déficit),
    1. `deficitMap G.N_max` es una involución exacta en `ℝ`,
    2. la compuerta discreta mixta `(N < N_crit) ∧ (L > L_crit)` es lógicamente isomorfa a
       una compuerta conjuntiva positiva estándar `(Ñ > Ñ_crit) ∧ (L > L_crit)` con
       `Ñ_crit = N_max - N_crit > 0`,
    3. el canal de carencia dualizado `dualDeficitChannel G` es monótono creciente en `Ñ`, y
    4. la compuerta continua se factoriza exactamente en la coordenada de déficit como
       `mcgAnd G N L = dualDeficitChannel G (deficitMap G.N_max N) * G.g_sig L`. -/
theorem inverted_cmin_duality_iso (G : MixedConjunctiveGate) :
    0 < deficitCrit G.N_max G.N_crit ∧
      (∀ N, deficitMap G.N_max (deficitMap G.N_max N) = N) ∧
      (∀ N L, mcgDiscreteAnd G N L ↔
        standardConjunctiveGate (deficitCrit G.N_max G.N_crit) G.L_crit
          (deficitMap G.N_max N) L) ∧
      Monotone (dualDeficitChannel G) ∧
      (∀ N L, mcgAnd G N L = dualDeficitChannel G (deficitMap G.N_max N) * G.g_sig L) := by
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · unfold deficitCrit
    linarith [G.hN_max_gt]
  · intro N
    unfold deficitMap
    ring
  · intro N L
    unfold mcgDiscreteAnd standardConjunctiveGate deficitCrit deficitMap
    constructor <;> rintro ⟨h1, h2⟩ <;> exact ⟨by linarith, h2⟩
  · intro Nd₁ Nd₂ hle
    unfold dualDeficitChannel deficitMap
    apply G.hg_def_antitone
    linarith
  · intro N L
    unfold mcgAnd dualDeficitChannel deficitMap
    have hinv : G.N_max - (G.N_max - N) = N := by ring
    rw [hinv]

/-- **Teorema T60 (`mixed_quadrant_activation`):**
    Caracterización exacta y no-vacuidad del cuadrante mixto activo:
    1. La compuerta continua se dispara (`θ_act < G_AND(N, L)`) si y solo si el estado
       pertenece al cuadrante mixto `(N < N_crit) ∧ (L > L_crit)`.
    2. Existe siempre un estado físico positivo `(N, L)` en el cuadrante mixto con
       activación estricta (`0 < N < N_crit`, `L_crit < L`, `θ_act < G_AND(N, L)`).
    3. Todo estado del cuadrante mixto activo domina estrictamente a cualquier estado en
       los tres cuadrantes suprimidos (`G_AND(N₂, L₂) < G_AND(N₁, L₁)`). -/
theorem mixed_quadrant_activation (G : MixedConjunctiveGate) :
    (∀ N L, G.θ_act < mcgAnd G N L ↔ mcgDiscreteAnd G N L) ∧
      (∃ N L, 0 < N ∧ N < G.N_crit ∧ G.L_crit < L ∧ G.θ_act < mcgAnd G N L) ∧
      (∀ N₁ L₁ N₂ L₂, mcgDiscreteAnd G N₁ L₁ → ¬ mcgDiscreteAnd G N₂ L₂ →
        mcgAnd G N₂ L₂ < mcgAnd G N₁ L₁) := by
  have hiff : ∀ N L, G.θ_act < mcgAnd G N L ↔ mcgDiscreteAnd G N L := by
    intro N L
    constructor
    · intro hact
      by_contra hnot
      unfold mcgDiscreteAnd at hnot
      by_cases hN : G.N_crit ≤ N
      · exact not_lt_of_ge (le_of_lt (healthy_tissue_suppression G L hN).2.1) hact
      · push_neg at hN
        have hL : L ≤ G.L_crit := by
          by_contra hLgt
          push_neg at hLgt
          exact hnot ⟨hN, hLgt⟩
        exact not_lt_of_ge (le_of_lt (zero_signal_suppression G N hL).2.1) hact
    · rintro ⟨hN, hL⟩
      have hdef_on : G.α_on ≤ G.g_def N := G.hg_def_on N hN
      have hsig_on : G.α_on ≤ G.g_sig L := G.hg_sig_on L hL
      have hprod : G.α_on ^ 2 ≤ mcgAnd G N L := by
        unfold mcgAnd
        nlinarith [G.hα_pos]
      exact lt_of_lt_of_le G.hθ_lt_on hprod
  refine ⟨hiff, ?_, ?_⟩
  · refine ⟨G.N_crit / 2, G.L_crit + 1, half_pos G.hN_crit_pos, by linarith [G.hN_crit_pos],
      by linarith, ?_⟩
    exact (hiff (G.N_crit / 2) (G.L_crit + 1)).mpr ⟨by linarith [G.hN_crit_pos], by linarith⟩
  · intro N₁ L₁ N₂ L₂ h1 h2
    have hact1 : G.θ_act < mcgAnd G N₁ L₁ := (hiff N₁ L₁).mpr h1
    have hsup2 : mcgAnd G N₂ L₂ ≤ G.θ_act := by
      by_contra hgt
      push_neg at hgt
      exact h2 ((hiff N₂ L₂).mp hgt)
    exact lt_of_le_of_lt hsup2 hact1

/-! ### Puente estructural con Capa 12 (`PrimaryAxioms` / `AX:APC`) -/

/-- **Teorema T61 (`mcg_apc_local_limit_bridge`):**
    Puente con Capa 12 (`PrimaryAxioms` / `AX:APC`, `apc_classical_local_limit`): en el
    límite causal local (`M k = 0` para `k ≥ 1`) con monopolo acoplado por compuerta
    conjuntiva mixta `M 0 = mcgAnd G N L · Φ` (`0 < Φ`), el flujo causal multipolar
    coincide exactamente con `mcgAnd G N L · Φ`, queda estrictamente por debajo del umbral
    colectivo `θ_act · Φ` bajo ablación de tejido sano (`N ≥ N_crit`) o ablación de señal
    (`L ≤ L_crit`), y supera `θ_act · Φ` si y solo si el sistema opera en el cuadrante
    mixto activo `(N < N_crit) ∧ (L > L_crit)`. -/
theorem mcg_apc_local_limit_bridge (G : MixedConjunctiveGate) (M : ℕ → ℝ) (kMax : ℕ)
    {N L Φ : ℝ} (hΦ : 0 < Φ)
    (hmono : M 0 = mcgAnd G N L * Φ)
    (hlocal : ∀ k, 1 ≤ k → M k = 0) :
    (∑ k ∈ Finset.range (kMax + 1), (-1 : ℝ) ^ k * M k = mcgAnd G N L * Φ) ∧
      ((G.N_crit ≤ N ∨ L ≤ G.L_crit) →
        ∑ k ∈ Finset.range (kMax + 1), (-1 : ℝ) ^ k * M k < G.θ_act * Φ) ∧
      (G.θ_act * Φ < ∑ k ∈ Finset.range (kMax + 1), (-1 : ℝ) ^ k * M k ↔
        mcgDiscreteAnd G N L) := by
  have hsum : ∑ k ∈ Finset.range (kMax + 1), (-1 : ℝ) ^ k * M k = mcgAnd G N L * Φ := by
    rw [apc_classical_local_limit M kMax hlocal, hmono]
  refine ⟨hsum, ?_, ?_⟩
  · intro hab
    rw [hsum]
    rcases hab with hN | hL
    · exact mul_lt_mul_of_pos_right (healthy_tissue_suppression G L hN).2.1 hΦ
    · exact mul_lt_mul_of_pos_right (zero_signal_suppression G N hL).2.1 hΦ
  · rw [hsum]
    constructor
    · intro hgt
      have hact : G.θ_act < mcgAnd G N L := lt_of_mul_lt_mul_right hgt (le_of_lt hΦ)
      exact ((mixed_quadrant_activation G).1 N L).mp hact
    · intro hdisc
      have hact : G.θ_act < mcgAnd G N L := ((mixed_quadrant_activation G).1 N L).mpr hdisc
      exact mul_lt_mul_of_pos_right hact hΦ

/-! ### Testigos concretos numéricos (verificación de no-vacuidad bi-dominio DIC + IMM) -/

/-- Testigo concreto representativo de *Dictyostelium* (`DIC`, `exp11`):
    `N_crit = 0.25` (inanición `BIO-N0`), `L_crit = 0.16` (`HYD-N2`), `N_max = 1`. -/
def mcgWitnessDictyostelium : MixedConjunctiveGate where
  N_crit := 1 / 4
  L_crit := 4 / 25
  N_max := 1
  ε_off := 1 / 20
  α_on := 9 / 10
  θ_act := 1 / 2
  g_def := fun N => if N < 1 / 4 then 9 / 10 else 1 / 20
  g_sig := fun L => if 4 / 25 < L then 9 / 10 else 1 / 20
  hN_crit_pos := by norm_num
  hL_crit_pos := by norm_num
  hN_max_gt := by norm_num
  hε_nonneg := by norm_num
  hα_pos := by norm_num
  hα_le_one := by norm_num
  hθ_gt_off := by norm_num
  hθ_lt_on := by norm_num
  hg_def_bounds := fun N => by dsimp only; split_ifs <;> norm_num
  hg_sig_bounds := fun L => by dsimp only; split_ifs <;> norm_num
  hg_def_antitone := fun N₁ N₂ hle => by
    dsimp only
    split_ifs <;> linarith
  hg_sig_monotone := fun L₁ L₂ hle => by
    dsimp only
    split_ifs <;> linarith
  hg_def_off := fun N hN => by
    dsimp only
    rw [if_neg (not_lt.mpr hN)]
  hg_def_on := fun N hN => by
    dsimp only
    rw [if_pos hN]
  hg_sig_off := fun L hL => by
    dsimp only
    rw [if_neg (not_lt.mpr hL)]
  hg_sig_on := fun L hL => by
    dsimp only
    rw [if_pos hL]

/-- Testigo concreto representativo de enjambre de neutrófilos (`IMM`, `exp29`):
    `N_crit = 0.32` (déficit metabólico), `L_crit = 0.28` (LTB4 difusivo), `N_max = 1`. -/
def mcgWitnessImmune : MixedConjunctiveGate where
  N_crit := 8 / 25
  L_crit := 7 / 25
  N_max := 1
  ε_off := 1 / 20
  α_on := 9 / 10
  θ_act := 1 / 2
  g_def := fun N => if N < 8 / 25 then 9 / 10 else 1 / 20
  g_sig := fun L => if 7 / 25 < L then 9 / 10 else 1 / 20
  hN_crit_pos := by norm_num
  hL_crit_pos := by norm_num
  hN_max_gt := by norm_num
  hε_nonneg := by norm_num
  hα_pos := by norm_num
  hα_le_one := by norm_num
  hθ_gt_off := by norm_num
  hθ_lt_on := by norm_num
  hg_def_bounds := fun N => by dsimp only; split_ifs <;> norm_num
  hg_sig_bounds := fun L => by dsimp only; split_ifs <;> norm_num
  hg_def_antitone := fun N₁ N₂ hle => by
    dsimp only
    split_ifs <;> linarith
  hg_sig_monotone := fun L₁ L₂ hle => by
    dsimp only
    split_ifs <;> linarith
  hg_def_off := fun N hN => by
    dsimp only
    rw [if_neg (not_lt.mpr hN)]
  hg_def_on := fun N hN => by
    dsimp only
    rw [if_pos hN]
  hg_sig_off := fun L hL => by
    dsimp only
    rw [if_neg (not_lt.mpr hL)]
  hg_sig_on := fun L hL => by
    dsimp only
    rw [if_pos hL]

example :
    mcgWitnessDictyostelium.θ_act < mcgAnd mcgWitnessDictyostelium (1 / 10) (1 / 2) ∧
      mcgAnd mcgWitnessImmune (4 / 5) (1 / 2) < mcgWitnessImmune.θ_act ∧
      mcgWitnessImmune.θ_act < mcgOr mcgWitnessImmune (4 / 5) (1 / 2) ∧
      mcgAnd mcgWitnessImmune (6 / 25) 0 < mcgWitnessImmune.θ_act ∧
      mcgWitnessImmune.θ_act < mcgAnd mcgWitnessImmune (6 / 25) (1 / 2) := by
  have hdic := ((mixed_quadrant_activation mcgWitnessDictyostelium).1 (1 / 10) (1 / 2)).mpr
    ⟨by unfold mcgWitnessDictyostelium; norm_num, by unfold mcgWitnessDictyostelium; norm_num⟩
  have hsep := conjunctive_eliminates_false_alarm mcgWitnessImmune
    (show mcgWitnessImmune.N_crit < 4 / 5 by unfold mcgWitnessImmune; norm_num)
    (show mcgWitnessImmune.L_crit < 1 / 2 by unfold mcgWitnessImmune; norm_num)
  have hzero := (zero_signal_suppression mcgWitnessImmune (6 / 25)
    (show (0 : ℝ) ≤ mcgWitnessImmune.L_crit by unfold mcgWitnessImmune; norm_num)).2.1
  have himm := ((mixed_quadrant_activation mcgWitnessImmune).1 (6 / 25) (1 / 2)).mpr
    ⟨by unfold mcgWitnessImmune; norm_num, by unfold mcgWitnessImmune; norm_num⟩
  exact ⟨hdic, hsep.1, hsep.2.1, hzero, himm⟩

end

end ECIT
