import Mathlib.Data.Real.Basic
import Mathlib.Tactic
import ECIT.FECSubstitution
import ECIT.MixedConjunctiveGate

/-!
# ECIT — Capa 19: Composición de Sistemas ICE Concurrentes y Cascadas Escalonadas (T62–T67 + Puente)

Formalización en Lean 4 de la teoría composicional de sistemas ICE concurrentes, cascadas
secuenciales de compuertas contextuales $C_{\min}^{(k)}$, redes de perspectivas antagónicas
(`CH:PERSPECTIVE_NETWORK`) y ciclicidad por morfismo de retorno (`CH:CYCLICITY`).

Resultados principales:
- **T62 (`staged_gate_dormancy`)**: Latencia / enmascaramiento tardío en cascadas secuenciales
  de compuertas conjuntivas `G_cascade = ∏_k g_k(c_k)`. Si cualquier compuerta previa `k < j`
  está cerrada (`g_k(c_k) = 0`), la salida es idénticamente `0` y estrictamente invariante ante
  cualquier variación de la variable tardía `c_j`.
- **T63 (`staged_gate_late_veto`)**: Veto tardío y activación conjunta. Aun con todas las
  compuertas previas abiertas (`g_k > 0` para `k < m`), cerrar la compuerta final (`g_m = 0`)
  colapsa la emergencia completa a `0`; recíprocamente, abrir todas las etapas garantiza `E > 0`,
  y bajo no-negatividad `G_cascade > 0 ↔ ∀ k, g_k(c_k) > 0`.
- **T64 (`non_flattening_false_alarm`)**: Teorema de no-aplanamiento. Toda aproximación
  aditiva/plana `G_flat = ∑_k w_k · g_k(c_k)` con pesos positivos (`w_k > 0`) asigna señal
  estrictamente positiva (`G_flat > 0`) cuando existe al menos una etapa abierta (`g_j > 0`),
  aun cuando una etapa obligatoria está cerrada (`g_i = 0`, `G_cascade = 0`).
- **T65 (`perspective_network_antagonistic_coexistence`)**: Formalización de
  `CH:PERSPECTIVE_NETWORK`. Sobre un sustrato macro compartido con perspectivas locales
  antagónicas (`E_A, E_B ≥ 0`, `E_A + E_B ≤ E_sys`), la coexistencia estable de competencia
  suma-cero local con super-emergencia positiva (`E_sys > 0`) ocurre si y solo si el contexto
  macro compartido satisface `C_sys > C_crit`.
- **T66 (`cyclicity_return_morphism_stability`)**: Formalización de `CH:CYCLICITY`. Bajo un
  morfismo de retorno `φ` que regenera el contexto macro por encima de `C_next > C_crit` siempre
  que `E_sys ≥ E_min > 0`, la cadena cíclica persiste inductivamente para todo ciclo `t : ℕ`
  (`∀ t, 0 < E_sys(C_t)`).
- **T67 (`institutional_substrate_collapse`)**: Colapso del sustrato compartido. Si la erosión
  meso-nivel reduce `C_sys ≤ C_crit`, se anula `E_sys = 0`, se rompe el morfismo de retorno para
  todos los ciclos subsiguientes (bajo `φ 0 ≤ C_crit`), y por la cota de acoplamiento
  `E_A + E_B ≤ E_sys` colapsan simultáneamente ambas emergencias locales antagónicas
  (`E_A = 0 ∧ E_B = 0`).
- **Puente Capas 17–18 (`dynamic_cmin_substitution_bridge`)**: La rotación del subconjunto
  activo `C_min(t)` sobre una familia de regímenes acoplados `(FECSourceSystem, MixedConjunctiveGate)`
  preserva viabilidad estrictamente positiva para todo `t : ℕ` siempre que el régimen activo
  opere dentro de su ventana habitable `AX:FSW` y cuadrante mixto `AX:MCG`, conectando
  directamente con `FECSubstitution.lean` y `MixedConjunctiveGate.lean`.
-/

namespace ECIT

open scoped BigOperators

noncomputable section

/-! ### Sección 1: Cascadas secuenciales de compuertas `C_min^{(k)}` (T62–T64) -/

/-- Cascada secuencial multiplicativa de `m` compuertas conjuntivas
    `G_cascade(g, c) = ∏_{k : Fin m} g k (c k)`. Generaliza la compuerta conjuntiva
    bi-canal de `AX:MCG` a un embudo escalonado de `m` etapas obligatorias. -/
def stagedCascade {m : ℕ} (g : Fin m → ℝ → ℝ) (c : Fin m → ℝ) : ℝ :=
  ∏ k : Fin m, g k (c k)

/-- Aproximación aditiva/plana con pesos `w : Fin m → ℝ`:
    `G_flat(w, g, c) = ∑_{k : Fin m} w k * g k (c k)`. -/
def flatGate {m : ℕ} (w : Fin m → ℝ) (g : Fin m → ℝ → ℝ) (c : Fin m → ℝ) : ℝ :=
  ∑ k : Fin m, w k * g k (c k)

/-- **Teorema T62 (`staged_gate_dormancy` — Latencia / Enmascaramiento Tardío):**
    En una cascada secuencial de `m` compuertas conjuntivas, si cualquier compuerta previa
    `k < j` está cerrada (`g k (c k) = 0`), entonces:
    1. la salida de la cascada es idénticamente `0`,
    2. la salida permanece idénticamente `0` bajo cualquier sustitución de la variable tardía
       `c_j ↦ x`, y
    3. la cascada es estrictamente invariante ante cualquier variación de la variable tardía
       `c_j` (`G_cascade(c[j ↦ x]) = G_cascade(c[j ↦ y])`). -/
theorem staged_gate_dormancy {m : ℕ} (g : Fin m → ℝ → ℝ) (c : Fin m → ℝ)
    {k j : Fin m} (hkj : k < j) (hclosed : g k (c k) = 0) :
    stagedCascade g c = 0 ∧
      (∀ x : ℝ, stagedCascade g (Function.update c j x) = 0) ∧
      (∀ x y : ℝ, stagedCascade g (Function.update c j x) =
        stagedCascade g (Function.update c j y)) := by
  have hne : k ≠ j := ne_of_lt hkj
  have hzero : stagedCascade g c = 0 := by
    unfold stagedCascade
    exact Finset.prod_eq_zero (Finset.mem_univ k) hclosed
  have hupd : ∀ x : ℝ, stagedCascade g (Function.update c j x) = 0 := by
    intro x
    unfold stagedCascade
    apply Finset.prod_eq_zero (Finset.mem_univ k)
    simp [Function.update, hne, hclosed]
  refine ⟨hzero, hupd, ?_⟩
  intro x y
  rw [hupd x, hupd y]

/-- **Teorema T63 (`staged_gate_late_veto` — Veto Tardío y Activación Conjunta):**
    En una cascada no vacía de `m + 1` etapas:
    1. *(Veto tardío)* aun con todas las compuertas previas abiertas (`0 < g k (c k)` para
       todo `k < Fin.last m`), cerrar la compuerta final (`g (Fin.last m) (c (Fin.last m)) = 0`)
       colapsa la emergencia completa a `0`;
    2. *(Activación conjunta)* abrir todas las etapas (`∀ k, 0 < g k (c k)`) garantiza
       emergencia estrictamente positiva (`0 < stagedCascade g c`);
    3. *(Caracterización exacta bajo no-negatividad)* si `∀ k, 0 ≤ g k (c k)`, entonces
       `0 < stagedCascade g c ↔ ∀ k, 0 < g k (c k)`. -/
theorem staged_gate_late_veto {m : ℕ} (g : Fin (m + 1) → ℝ → ℝ) (c : Fin (m + 1) → ℝ) :
    ((∀ k : Fin (m + 1), k < Fin.last m → 0 < g k (c k)) →
      g (Fin.last m) (c (Fin.last m)) = 0 →
      stagedCascade g c = 0) ∧
    ((∀ k : Fin (m + 1), 0 < g k (c k)) →
      0 < stagedCascade g c) ∧
    ((∀ k : Fin (m + 1), 0 ≤ g k (c k)) →
      (0 < stagedCascade g c ↔ ∀ k : Fin (m + 1), 0 < g k (c k))) := by
  have hall_pos : (∀ k : Fin (m + 1), 0 < g k (c k)) → 0 < stagedCascade g c := by
    intro hpos
    unfold stagedCascade
    exact Finset.prod_pos (fun k _ => hpos k)
  refine ⟨?_, hall_pos, ?_⟩
  · intro _ hveto
    unfold stagedCascade
    exact Finset.prod_eq_zero (Finset.mem_univ (Fin.last m)) hveto
  · intro hnonneg
    constructor
    · intro hprod k
      have hge : 0 ≤ g k (c k) := hnonneg k
      rcases lt_or_eq_of_le hge with hlt | heq
      · exact hlt
      · exfalso
        have hz : stagedCascade g c = 0 := by
          unfold stagedCascade
          exact Finset.prod_eq_zero (Finset.mem_univ k) heq.symm
        linarith
    · exact hall_pos

/-- **Teorema T64 (`non_flattening_false_alarm` — Teorema de No-Aplanamiento):**
    Toda aproximación aditiva/plana `G_flat = ∑_k w_k · g_k(c_k)` con pesos estrictamente
    positivos (`∀ k, 0 < w k`) sobre compuertas no negativas (`∀ k, 0 ≤ g k (c k)`) asigna
    señal estrictamente positiva (`0 < G_flat`, acotada inferiormente por `w j * g j (c j)`)
    siempre que exista una etapa activa `j` (`0 < g j (c j)`), aun cuando una etapa
    obligatoria `i` esté cerrada (`g i (c i) = 0`) y la cascada real sea exactamente `0`. -/
theorem non_flattening_false_alarm {m : ℕ} (w : Fin m → ℝ)
    (g : Fin m → ℝ → ℝ) (c : Fin m → ℝ)
    (hw : ∀ k : Fin m, 0 < w k)
    (hnonneg : ∀ k : Fin m, 0 ≤ g k (c k))
    {i j : Fin m}
    (hclosed : g i (c i) = 0)
    (hopen : 0 < g j (c j)) :
    stagedCascade g c = 0 ∧
      w j * g j (c j) ≤ flatGate w g c ∧
      0 < flatGate w g c := by
  have hcas : stagedCascade g c = 0 := by
    unfold stagedCascade
    exact Finset.prod_eq_zero (Finset.mem_univ i) hclosed
  have hterm_pos : 0 < w j * g j (c j) := mul_pos (hw j) hopen
  have hle : w j * g j (c j) ≤ flatGate w g c := by
    unfold flatGate
    exact Finset.single_le_sum (fun k _ => mul_nonneg (le_of_lt (hw k)) (hnonneg k))
      (Finset.mem_univ j)
  exact ⟨hcas, hle, lt_of_lt_of_le hterm_pos hle⟩

/-! ### Sección 2: Redes de Perspectivas y Ciclicidad Micro–Meso–Macro (T65–T67) -/

/-- Sistema ICE macro compartido que sustenta perspectivas locales antagónicas
    (`CH:PERSPECTIVE_NETWORK`) y dinámica cíclica por morfismo de retorno (`CH:CYCLICITY`).
    Todas las hipótesis de umbral y positividad son explícitas. -/
structure PerspectiveNetworkSystem where
  /-- Umbral crítico del contexto macro compartido `C_crit > 0`. -/
  C_crit : ℝ
  /-- Funcional de super-emergencia macro `E_sys(C_sys)`. -/
  E_sys : ℝ → ℝ
  hC_crit_pos : 0 < C_crit
  hE_nonneg : ∀ C, 0 ≤ E_sys C
  hE_off : ∀ C, C ≤ C_crit → E_sys C = 0
  hE_on : ∀ C, C_crit < C → 0 < E_sys C

/-- Factibilidad presupuestaria de dos emergencias locales antagónicas `(E_A, E_B)`
    anidadas dentro del sustrato macro compartido `E_sys(C_sys)`:
    `0 ≤ E_A ∧ 0 ≤ E_B ∧ E_A + E_B ≤ E_sys(C_sys)`. -/
def budgetFeasible (P : PerspectiveNetworkSystem) (C_sys E_A E_B : ℝ) : Prop :=
  0 ≤ E_A ∧ 0 ≤ E_B ∧ E_A + E_B ≤ P.E_sys C_sys

/-- Coexistencia antagónica activa sobre el sustrato compartido: super-emergencia positiva
    `0 < E_sys(C_sys)` y existencia de asignaciones estrictamente positivas en la frontera
    suma-cero `E_A + E_B = E_sys(C_sys)`. -/
def antagonisticCoexistence (P : PerspectiveNetworkSystem) (C_sys : ℝ) : Prop :=
  0 < P.E_sys C_sys ∧
    ∃ E_A E_B, 0 < E_A ∧ 0 < E_B ∧ E_A + E_B = P.E_sys C_sys

/-- Evolución discreta del contexto macro bajo un morfismo de retorno `φ : ℝ → ℝ`:
    `C^{(0)} = C₀`, `C^{(t+1)} = φ(E_sys(C^{(t)}))`. -/
def cyclicContext (P : PerspectiveNetworkSystem) (φ : ℝ → ℝ) (C₀ : ℝ) : ℕ → ℝ
  | 0 => C₀
  | t + 1 => φ (P.E_sys (cyclicContext P φ C₀ t))

/-- **Teorema T65 (`perspective_network_antagonistic_coexistence` — `CH:PERSPECTIVE_NETWORK`):**
    Sobre un sustrato compartido `P : PerspectiveNetworkSystem`:
    1. la super-emergencia es positiva si y solo si `C_sys > C_crit`;
    2. la coexistencia estable de competencia suma-cero local (`E_A, E_B > 0`,
       `E_A + E_B = E_sys(C_sys)`) con super-emergencia positiva ocurre si y solo si
       `C_sys > C_crit`;
    3. en la frontera de presupuesto (`E_A + E_B = E_sys(C_sys)`), toda ganancia de la
       perspectiva `A` (`E_A < E_A'`) implica una pérdida estricta de la perspectiva `B`
       (`E_B' < E_B`), formalizando antagonismo suma-cero local anidado en un sustrato
       compartido viable. -/
theorem perspective_network_antagonistic_coexistence (P : PerspectiveNetworkSystem) (C_sys : ℝ) :
    (P.C_crit < C_sys ↔ 0 < P.E_sys C_sys) ∧
      (P.C_crit < C_sys ↔ antagonisticCoexistence P C_sys) ∧
      (∀ E_A E_B E_A' E_B',
        E_A + E_B = P.E_sys C_sys →
        E_A' + E_B' = P.E_sys C_sys →
        E_A < E_A' → E_B' < E_B) := by
  have hpos_iff : P.C_crit < C_sys ↔ 0 < P.E_sys C_sys := by
    constructor
    · exact P.hE_on C_sys
    · intro hpos
      by_contra hle
      push_neg at hle
      have hz := P.hE_off C_sys hle
      linarith
  have hcoex_iff : P.C_crit < C_sys ↔ antagonisticCoexistence P C_sys := by
    constructor
    · intro hgt
      have hpos : 0 < P.E_sys C_sys := P.hE_on C_sys hgt
      refine ⟨hpos, P.E_sys C_sys / 2, P.E_sys C_sys / 2, half_pos hpos, half_pos hpos, ?_⟩
      ring
    · intro hcoex
      exact hpos_iff.mpr hcoex.1
  refine ⟨hpos_iff, hcoex_iff, ?_⟩
  intro E_A E_B E_A' E_B' h1 h2 hlt
  linarith

/-- **Teorema T66 (`cyclicity_return_morphism_stability` — `CH:CYCLICITY`):**
    Bajo un morfismo de retorno `φ` que regenera el contexto macro por encima de
    `C_next > C_crit` siempre que la super-emergencia alcance el piso operativo
    `E_min > 0` (`∀ E, E_min ≤ E → C_next ≤ φ E`), si todo contexto `C ≥ C_next` produce
    `E_sys(C) ≥ E_min` y el estado inicial cumple `C_next ≤ C₀`, entonces la cadena cíclica
    persiste inductivamente para todo ciclo `t : ℕ`:
    `C_next ≤ C^{(t)}`, `C_crit < C^{(t)}`, `E_min ≤ E_sys(C^{(t)})` y `0 < E_sys(C^{(t)})`. -/
theorem cyclicity_return_morphism_stability (P : PerspectiveNetworkSystem) (φ : ℝ → ℝ)
    {C₀ C_next E_min : ℝ}
    (hE_min_pos : 0 < E_min)
    (hC_next_gt : P.C_crit < C_next)
    (hreg : ∀ E, E_min ≤ E → C_next ≤ φ E)
    (hfloor : ∀ C, C_next ≤ C → E_min ≤ P.E_sys C)
    (hinit : C_next ≤ C₀) :
    ∀ t : ℕ,
      C_next ≤ cyclicContext P φ C₀ t ∧
        P.C_crit < cyclicContext P φ C₀ t ∧
        E_min ≤ P.E_sys (cyclicContext P φ C₀ t) ∧
        0 < P.E_sys (cyclicContext P φ C₀ t) := by
  have hctx : ∀ t : ℕ, C_next ≤ cyclicContext P φ C₀ t := by
    intro t
    induction t with
    | zero => exact hinit
    | succ k ih =>
      unfold cyclicContext
      exact hreg _ (hfloor _ ih)
  intro t
  have hct := hctx t
  have hgt : P.C_crit < cyclicContext P φ C₀ t := lt_of_lt_of_le hC_next_gt hct
  have hemin : E_min ≤ P.E_sys (cyclicContext P φ C₀ t) := hfloor _ hct
  exact ⟨hct, hgt, hemin, lt_of_lt_of_le hE_min_pos hemin⟩

/-- **Teorema T67 (`institutional_substrate_collapse` — Colapso del Sustrato Compartido):**
    Si la erosión meso-nivel reduce el contexto macro compartido a `C_sys ≤ C_crit`, entonces:
    1. la super-emergencia colapsa exactamente (`E_sys(C_sys) = 0`);
    2. bajo todo morfismo de retorno sin generación espontánea (`φ 0 ≤ C_crit`), el bucle
       cíclico se rompe de forma permanente para todo ciclo `t : ℕ`
       (`cyclicContext P φ C_sys t ≤ C_crit ∧ E_sys(cyclicContext P φ C_sys t) = 0`);
    3. por la cota de acoplamiento `budgetFeasible P C_sys E_A E_B`, colapsan simultáneamente
       ambas emergencias locales antagónicas (`E_A = 0 ∧ E_B = 0`). -/
theorem institutional_substrate_collapse (P : PerspectiveNetworkSystem) (φ : ℝ → ℝ)
    {C_sys : ℝ}
    (herosion : C_sys ≤ P.C_crit)
    (hno_spont : φ 0 ≤ P.C_crit) :
    P.E_sys C_sys = 0 ∧
      (∀ t : ℕ,
        cyclicContext P φ C_sys t ≤ P.C_crit ∧
        P.E_sys (cyclicContext P φ C_sys t) = 0) ∧
      (∀ E_A E_B, budgetFeasible P C_sys E_A E_B → E_A = 0 ∧ E_B = 0) := by
  have hE0 : P.E_sys C_sys = 0 := P.hE_off C_sys herosion
  have hloop : ∀ t : ℕ,
      cyclicContext P φ C_sys t ≤ P.C_crit ∧
      P.E_sys (cyclicContext P φ C_sys t) = 0 := by
    intro t
    induction t with
    | zero => exact ⟨herosion, hE0⟩
    | succ k ih =>
      have hnext_le : cyclicContext P φ C_sys (k + 1) ≤ P.C_crit := by
        unfold cyclicContext
        rw [ih.2]
        exact hno_spont
      exact ⟨hnext_le, P.hE_off _ hnext_le⟩
  refine ⟨hE0, hloop, ?_⟩
  intro E_A E_B ⟨hA0, hB0, hsum⟩
  rw [hE0] at hsum
  constructor <;> linarith

/-! ### Sección 3: Puente explícito con Capas 17–18 (`AX:FSW` + `AX:MCG`) -/

/-- Viabilidad acoplada de un régimen contextual `(S, G)` bajo sustitución energética
    (`u₁ = 0`, `AX:FSW`) y compuerta conjuntiva mixta (`AX:MCG`):
    `V(S, G, η, u₂, N, L) = fswViability S 0 u₂ η * mcgAnd G N L`. -/
def regimeViability (S : FECSourceSystem) (G : MixedConjunctiveGate)
    (η u₂ N L : ℝ) : ℝ :=
  fswViability S 0 u₂ η * mcgAnd G N L

/-- **Puente Capas 17–18 (`dynamic_cmin_substitution_bridge`):**
    Dada una familia finita de `k` regímenes contextuales `(S r, G r)` (`r : Fin k`) con
    aceptores activos `η r > 0` y capacidad sustituta suficiente (`AX:FSW`), si un selector
    dinámico `active : ℕ → Fin k` rota el subconjunto activo `C_min(t)` a lo largo del
    tiempo `t : ℕ` de modo que en cada instante `t` el régimen activo `r = active t` opera
    dentro de su ventana habitable bilateral (`fswMinFlux (S r) (η r) < u₂ t < (S r).u_max`)
    y su cuadrante mixto conjuntivo (`mcgDiscreteAnd (G r) (N t) (L t)`), entonces:
    1. *(Persistencia bajo rotación de `C_min(t)`)* la viabilidad acoplada del régimen activo
       es estrictamente positiva para todo `t : ℕ` (`0 < regimeViability ...`) con factor de
       compuerta superior a `(G (active t)).θ_act`, incluso bajo `u₁ = 0`;
    2. *(Colapso bajo fallo de ventana `AX:FSW`)* si en algún instante `t` el régimen activo
       sale de su ventana habitable (`u₂ ≤ u_min` o `u₂ ≥ u_max`), la viabilidad colapsa
       exactamente a `0`;
    3. *(Supresión bajo fallo de compuerta `AX:MCG`)* si el régimen activo incumple la
       compuerta mixta (`N ≥ N_crit` o `L ≤ L_crit`), su factor `mcgAnd` queda estrictamente
       por debajo del umbral de disparo `(G r).θ_act`. -/
theorem dynamic_cmin_substitution_bridge {k : ℕ}
    (S : Fin k → FECSourceSystem)
    (G : Fin k → MixedConjunctiveGate)
    (η : Fin k → ℝ)
    (hη : ∀ r : Fin k, 0 < η r)
    (hcap : ∀ r : Fin k, (S r).F_min < η r * (S r).κ₂ * (S r).u_max)
    (active : ℕ → Fin k)
    (u₂ N L : ℕ → ℝ) :
    ((∀ t : ℕ,
        fswMinFlux (S (active t)) (η (active t)) < u₂ t ∧
        u₂ t < (S (active t)).u_max ∧
        mcgDiscreteAnd (G (active t)) (N t) (L t)) →
      ∀ t : ℕ,
        0 < regimeViability (S (active t)) (G (active t)) (η (active t)) (u₂ t) (N t) (L t) ∧
        (G (active t)).θ_act < mcgAnd (G (active t)) (N t) (L t)) ∧
    (∀ (r : Fin k) (u N_val L_val : ℝ),
      (u ≤ fswMinFlux (S r) (η r) ∨ (S r).u_max ≤ u) →
      regimeViability (S r) (G r) (η r) u N_val L_val = 0) ∧
    (∀ (r : Fin k) (N_val L_val : ℝ),
      ((G r).N_crit ≤ N_val ∨ L_val ≤ (G r).L_crit) →
      mcgAnd (G r) N_val L_val < (G r).θ_act) := by
  refine ⟨?_, ?_, ?_⟩
  · intro hoper t
    set r := active t
    rcases hoper t with ⟨hlo, hhi, hdisc⟩
    have hw := bilateral_habitable_window (S r) (hη r) (hcap r)
    have hfsw_pos : 0 < fswViability (S r) 0 (u₂ t) (η r) := hw.2.2.1 (u₂ t) hlo hhi
    have hmcg_gt : (G r).θ_act < mcgAnd (G r) (N t) (L t) :=
      ((mixed_quadrant_activation (G r)).1 (N t) (L t)).mpr hdisc
    have hθ_pos : 0 < (G r).θ_act := lt_of_le_of_lt (G r).hε_nonneg (G r).hθ_gt_off
    have hmcg_pos : 0 < mcgAnd (G r) (N t) (L t) := lt_trans hθ_pos hmcg_gt
    exact ⟨mul_pos hfsw_pos hmcg_pos, hmcg_gt⟩
  · intro r u N_val L_val hout
    have hw := bilateral_habitable_window (S r) (hη r) (hcap r)
    unfold regimeViability
    rcases hout with hle | hge
    · rw [hw.2.2.2.1 u hle, zero_mul]
    · rw [hw.2.2.2.2 u hge, zero_mul]
  · intro r N_val L_val hsup
    rcases hsup with hN | hL
    · exact (healthy_tissue_suppression (G r) L_val hN).2.1
    · exact (zero_signal_suppression (G r) N_val hL).2.1

/-! ### Sección 4: Testigos concretos numéricos (verificación de no-vacuidad) -/

/-- Testigo concreto de sustrato macro compartido `E_sys(C) = max 0 (C - 1)`. -/
def perspectiveNetworkWitness : PerspectiveNetworkSystem where
  C_crit := 1
  E_sys := fun C => max 0 (C - 1)
  hC_crit_pos := by norm_num
  hE_nonneg := fun C => le_max_left 0 (C - 1)
  hE_off := fun C hle => max_eq_left (by linarith)
  hE_on := fun C hgt => lt_of_lt_of_le (by linarith) (le_max_right 0 (C - 1))

example :
    antagonisticCoexistence perspectiveNetworkWitness 2 ∧
      (∀ t : ℕ, 0 < perspectiveNetworkWitness.E_sys
        (cyclicContext perspectiveNetworkWitness (fun E => 1 + E) 2 t)) ∧
      (∀ E_A E_B, budgetFeasible perspectiveNetworkWitness (1 / 2) E_A E_B →
        E_A = 0 ∧ E_B = 0) := by
  have hcoex := ((perspective_network_antagonistic_coexistence perspectiveNetworkWitness 2).2.1).mp
    (show perspectiveNetworkWitness.C_crit < 2 by unfold perspectiveNetworkWitness; norm_num)
  have hcyc := cyclicity_return_morphism_stability perspectiveNetworkWitness (fun E => 1 + E)
    (C₀ := 2) (C_next := 2) (E_min := 1)
    (by norm_num)
    (by unfold perspectiveNetworkWitness; norm_num)
    (fun E hE => by dsimp only; linarith)
    (fun C hC => by
      unfold perspectiveNetworkWitness
      dsimp only
      exact le_trans (by linarith) (le_max_right 0 (C - 1)))
    (by norm_num)
  have hcol := (institutional_substrate_collapse perspectiveNetworkWitness (fun E => E)
    (C_sys := 1 / 2)
    (by unfold perspectiveNetworkWitness; norm_num)
    (by unfold perspectiveNetworkWitness; norm_num)).2.2
  exact ⟨hcoex, fun t => (hcyc t).2.2.2, hcol⟩

end

end ECIT
