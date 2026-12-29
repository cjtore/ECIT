# Axiomas Secundarios Promovidos en ECIT v4 (Capas 15–18)

**Versión:** 4.0 (Extensión formal canónica sobre el corpus ECIT v3)  
**Autor:** César Jacinto Briatore  
**Eje teórico:** Formulación axiomática de las Capas 15–18 (`AX:NZM`, `AX:NAF`, `AX:FSW`, `AX:MCG`) sobre la tríada $(I, C, E)$, puentes a las capas fundacionales y anclaje dual Lean 4 / validación bi-dominio.

---

## 1. Encuadre de Versión y Estatus Epistémico

El paper fundacional publicado en Zenodo ([`10.5281/zenodo.15015350`](https://doi.org/10.5281/zenodo.15015350), versión en español en [`paper/Spanish/ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md)) establece el núcleo de la **Teoría de Invariancia Contextual Emergente (ECIT)** correspondiente a las **Capas 1–14** (`T1–T39`, `61` declaraciones verificadas en Lean 4).

El presente documento recoge la declaración formal canónica de los cuatro **axiomas secundarios promovidos en ECIT v4 (Capas 15–18, `T40–T61`)**: `AX:NZM`, `AX:NAF`, `AX:FSW` y `AX:MCG`. Ninguno de estos principios fue postulado *a priori* fuera del marco fundacional; cada uno atravesó un protocolo estricto de cuatro etapas:

1. Detección de una brecha estructural o mecanismo candidato (`MECH-CAND-*`) no cubierto por las Capas 1–14.
2. Validación empírica en **dos dominios independientes** mediante simulaciones numéricas calibradas (`calibrated_simulation`) con controles de convergencia y ablaciones negativas obligatorias (o, en `AX:NZM`, contraste explícito entre núcleo oscilatorio con retroflujo y memoria positiva de cola pesada sin retroflujo).
3. Auditoría adversarial Red-Team registrada en [`knowledge/audits/`](../knowledge/audits/) con delimitación de fronteras falsadoras.
4. Verificación deductiva completa en **Lean 4 + Mathlib**, auditada en [`formalization/ECIT/Audit.lean`](../formalization/ECIT/Audit.lean) con **`95` declaraciones totales** (`61` fundacionales + `34` correspondientes a las Capas 15–18), **`0 sorryAx`** y **`0` axiomas propios** (solo axiomas estándar de Lean/Mathlib).

**Separación epistémica explícita:**

- Los **enunciados matemáticos y teoremas `T40–T61`** poseen estatus de **teorema formal deductivo** bajo las hipótesis explícitas de sus estructuras en Lean 4.
- Los **experimentos bi-dominio** asociados (`exp18`/`exp19`, `exp16`/`exp22`, `exp20`/`exp28`, `exp11`/`exp29`) poseen estatus de **simulación numérica calibrada** (`calibrated_simulation`): motivan, instancian físicamente y delimitan las fronteras empíricas de cada axioma, sin confundirse con prueba deductiva.
- La extensión de memoria positiva de cola pesada sin retroflujo (`MECH-CAND-002`, observada en `exp19`) permanece abierta como mecanismo candidato en [`knowledge/mechanisms_catalog.json`](../knowledge/mechanisms_catalog.json) y no se promueve aquí a axioma.

Para la trazabilidad completa entre Zenodo (v3) y ECIT v4 —incluyendo la corrección adimensional de `AX:AIC` y el arco empírico TEEA en LLMs locales— véase [`docs/ECIT_V4_ADDENDUM.md`](../docs/ECIT_V4_ADDENDUM.md).

---

## 2. Glosario Literal de Siglas (EN / ES)

Por consistencia con el paper fundacional ([`paper/Spanish/ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md)) y con el catálogo machine-readable [`knowledge/mechanisms_catalog.json`](../knowledge/mechanisms_catalog.json), las siglas conservan la convención en inglés del corpus original:

| Sigla | Capa / Tipo | Significado literal (EN) | Significado literal (ES) | Origen y módulo Lean 4 |
| :--- | :---: | :--- | :--- | :--- |
| **`AX:NZM`** | Capa 15 (`secondary_axiom`) | *Non-Markovian Nakajima–Zwanzig Memory* | **Memoria No-Markoviana de Nakajima–Zwanzig** | Brecha `IDEA-020` — [`NonMarkovianMemory.lean`](../formalization/ECIT/NonMarkovianMemory.lean) (`T40–T43`) |
| **`AX:NAF`** | Capa 16 (`secondary_axiom`) | *Noise-Assisted Facilitation* | **Facilitación Asistida por Ruido** | Promovido desde `MECH-CAND-001` — [`NoiseAssistedFacilitation.lean`](../formalization/ECIT/NoiseAssistedFacilitation.lean) (`T44–T50`) |
| **`AX:FSW`** | Capa 17 (`secondary_axiom`) | *FEC Substitution Window* | **Ventana de Sustitución de Fuente FEC** | Promovido desde `MECH-CAND-003` — [`FECSubstitution.lean`](../formalization/ECIT/FECSubstitution.lean) (`T51–T56`) |
| **`AX:MCG`** | Capa 18 (`secondary_axiom`) | *Mixed Conjunctive Gate* | **Compuerta Conjuntiva Mixta** | Promovido desde `MECH-CAND-005` — [`MixedConjunctiveGate.lean`](../formalization/ECIT/MixedConjunctiveGate.lean) (`T57–T61`) |
| **`AX:MRU`** | Capa 1 / 5B (`meta_axiom`) | *Meta-Axiom of Relational Universality* | **Meta-Axioma de Universalidad Relacional** | Núcleo fundacional ICE — [`Triad.lean`](../formalization/ECIT/Triad.lean) y [`MRU.lean`](../formalization/ECIT/MRU.lean) *(nota abajo)* |

> **Nota sobre `AX:MRU` (`meta_axiom`):** en [`knowledge/mechanisms_catalog.json`](../knowledge/mechanisms_catalog.json), `AX:MRU` está clasificado como `meta_axiom` —principio arquitectónico global de descomposición en la tríada $(I, C, E)$ y suma directa multinivel— y no como axioma secundario refutable por un único experimento aislado; recibe cobertura inductiva acumulada de los 22 experimentos auditados del repositorio.

---

## 3. Declaración Formal Canónica de los Axiomas Secundarios (Capas 15–18)

### 3.1 Axioma `AX:NZM` — Memoria No-Markoviana de Nakajima–Zwanzig (Capa 15)

**Enunciado:**
En un subsistema abierto $S$ acoplado a un contexto estructurado $E$ dentro de la tríada $(I, C, E)$, la evolución de la distinguibilidad reducida $`D_S(t)`$ no es necesariamente divisible en el sentido markoviano (GKSL). Bajo un flujo integro-diferencial con núcleo de memoria de Nakajima–Zwanzig $K(t - s)$, la ausencia de retroflujo informacional equivale exactamente a la no positividad puntual del flujo local $`\sigma(t) = dD/dt \le 0`$; mientras un núcleo no negativo ($`K \ge 0`$, $`D \ge 0`$) preserva la monotonicidad decreciente y anula la medida de Breuer–Laine–Piilo ($`\mathcal{N}_{\text{BLP}} = 0`$), un núcleo que cambia de signo con integral de memoria negativa habilita ventanas de medida positiva con crecimiento local de $D$ y $`\mathcal{N}_{\text{BLP}} > 0`$, sin comprometer la monotonicidad estricta del tiempo relacional del sistema dilatado compuesto $`\tau_{S+E}(t)`$.

**Formulación matemática e hipótesis exactas (`NonMarkovianMemory.lean`):**

Definimos el funcional contextual de memoria de Nakajima–Zwanzig, la tasa instantánea positiva de retroflujo y la medida BLP en $[0, T]$:

$$
C_{\text{mem}}[K, D](t) = \int_0^t K(t - s)\, D(s)\, ds, \qquad \sigma_+(t) = \max\lbrace 0, \sigma(t)\rbrace, \qquad \mathcal{N}_{\text{BLP}}(\sigma, T) = \int_0^T \max\lbrace 0, \sigma(t)\rbrace\, dt
$$

Un flujo de Nakajima–Zwanzig (`NakajimaZwanzigFlow K D`) satisface para todo $`t \in \mathbb{R}`$:

$$
\frac{dD}{dt}(t) = -C_{\text{mem}}[K, D](t) = -\int_0^t K(t - s)\, D(s)\, ds
$$

Bajo estas definiciones, los resultados probados establecen estrictamente:

1. **Caracterización exacta de BLP (`T40`):** para $T > 0$ y flujo $`\sigma`$ continuo en $[0, T]$, $`\mathcal{N}_{\text{BLP}}(\sigma, T) = 0 \iff \forall t \in [0, T],\; \sigma(t) \le 0`$.
2. **Límite markoviano (`T41`):** si $`K(u) \ge 0`$ para todo $`u \ge 0`$ y $`D(s) \ge 0`$ para todo $`s \ge 0`$, entonces $D$ es monótonamente no creciente en $`[0, \infty)`$ y $`\mathcal{N}_{\text{BLP}} = 0`$ para todo $`T \ge 0`$; análogamente, en dinámica GKSL local $`\sigma(t) = -\gamma(t) D(t)`$ con $`\gamma(t) \ge 0`$ y $`D(t) \ge 0`$ en $[0, T]$, se cumple $`\mathcal{N}_{\text{BLP}} = 0`$.
3. **Retroflujo inducido por cambio de signo (`T42`):** si existe $`t_0 \in [0, T]`$ ($T > 0$) donde $`C_{\text{mem}}[K, D](t_0) < 0`$ (o donde una tasa continua $`\gamma(t_0) < 0`$ con $`D(t_0) > 0`$), con $`C_{\text{mem}}[K, D]`$ continuo en $[0, T]$, existe un subintervalo $`[a, b] \subseteq [0, T]`$ ($a < b$) en el que $D$ crece estrictamente ($`D(a) < D(b)`$), $D$ deja de ser antítona en $[0, T]$ y $`\mathcal{N}_{\text{BLP}} > 0`$.
4. **Separación compuesto–reducido (`T43`):** aun cuando $`D_S`$ exhibe retroflujo local ($`\mathcal{N}_{\text{BLP}} > 0`$, $`D_S(a) < D_S(b)`$), para todo gradiente emergente continuo $`\text{gradSE}`$ del sistema dilatado $S + E$, el tiempo relacional compuesto $`\tau_{S+E}(t)`$ satisface $`\tau_{S+E}(a) < \tau_{S+E}(b)`$, es estrictamente monótono y permanece acotado ($`0 \le \tau_{S+E}(t) \le t`$ para todo $`t \ge 0`$).

**Condiciones de frontera y ablaciones falsadoras obligatorias:**

- *Límite markoviano / baño plano GKSL:* si se aplana el espectro del entorno o el núcleo satisface $`K(u) \ge 0`$ (o $`\gamma(t) \ge 0`$), el retroflujo debe colapsar exactamente a $`\mathcal{N}_{\text{BLP}} = 0`$.
- *Bifurcación frente a memoria positiva de cola pesada:* un núcleo no exponencial pero estrictamente positivo (p. ej., subdifusión fraccional de Caputo) desplaza umbrales colectivos sin generar retroflujo ($`\mathcal{N}_{\text{BLP}} = 0`$) y queda fuera del régimen oscilatorio $`\mathcal{N}_{\text{BLP}} > 0`$ de `AX:NZM`.
- *Frontera falsadora empírica:* acoplamiento a temperatura finita con múltiples modos incoherentes que borren los intervalos $`\gamma(t) < 0`$, o transporte activo dirigido superdifusivo ($`\alpha > 1`$) en el contraste difusivo.

**Puentes formales a capas fundacionales:**

- Con **Capa 2 (`RelationalTime.lean`, `AX:TAU`):** `T41a` (`markovian_limit_monotone_and_zero_blp`), `T43` (`composite_reduced_separation`) y `T43b` (`composite_reduced_separation_nz`) importan y preservan directamente [`relationalTime_strictMono`](../formalization/ECIT/RelationalTime.lean#L80) y [`relationalTime_bounds`](../formalization/ECIT/RelationalTime.lean#L99), acotando el alcance de la monotonicidad local al sistema dilatado $S + E$.

**Anclaje dual (Lean 4 + validación bi-dominio):**

- **Teoremas en Lean 4 ([`NonMarkovianMemory.lean`](../formalization/ECIT/NonMarkovianMemory.lean), `13` declaraciones en `Audit.lean`):**
  - `T40`: [`blpMeasure_nonneg`](../formalization/ECIT/NonMarkovianMemory.lean#L66), [`blpMeasure_eq_zero_of_nonpos`](../formalization/ECIT/NonMarkovianMemory.lean#L72), [`blpMeasure_pos_of_exists_pos`](../formalization/ECIT/NonMarkovianMemory.lean#L85), [`blpMeasure_eq_zero_iff`](../formalization/ECIT/NonMarkovianMemory.lean#L99).
  - `T41`: [`nz_nonneg_kernel_integral_nonneg`](../formalization/ECIT/NonMarkovianMemory.lean#L114), [`markovian_limit_monotone_and_zero_blp`](../formalization/ECIT/NonMarkovianMemory.lean#L128), [`markovian_gksl_limit_zero_blp`](../formalization/ECIT/NonMarkovianMemory.lean#L161).
  - `T42`: [`sign_changing_kernel_neg_integral`](../formalization/ECIT/NonMarkovianMemory.lean#L174), [`local_backflow_window_and_pos_blp`](../formalization/ECIT/NonMarkovianMemory.lean#L190), [`negative_decay_rate_enables_backflow`](../formalization/ECIT/NonMarkovianMemory.lean#L264), [`nz_memory_backflow_pos_blp`](../formalization/ECIT/NonMarkovianMemory.lean#L283).
  - `T43`: [`composite_reduced_separation`](../formalization/ECIT/NonMarkovianMemory.lean#L303), [`composite_reduced_separation_nz`](../formalization/ECIT/NonMarkovianMemory.lean#L323).
- **Auditorías empíricas (`calibrated_simulation`):**
  - Dominio cuántico (`QNT`): [`exp18_nonmarkovian_backflow_theory_audit.json`](../knowledge/audits/exp18_nonmarkovian_backflow_theory_audit.json) (`IDEA-020`) — pseudomodo Jaynes–Cummings 4×4 con $`\gamma_0/\lambda = 20`$ alcanza $`\mathcal{N}_{\text{BLP}} = 1.1882`$ y $`\gamma(t) < 0`$ en el `44.6%` del horizonte; las ablaciones de baño plano GKSL y acoplamiento débil colapsan exactamente a $`\mathcal{N}_{\text{BLP}} = 0.0000`$.
  - Contraste biofísico (`BIO`): [`exp19_subdiffusion_crowded_cell_theory_audit.json`](../knowledge/audits/exp19_subdiffusion_crowded_cell_theory_audit.json) (`IDEA-021`) — subdifusión fraccional de Caputo con cola ley de potencia estrictamente positiva (`86.2x`) desplaza umbrales (`BIO-N1` $`S_{\text{crit}}`$ `+49.0%` en $`\alpha = 0.60`$ y `+66.8%` en $`\alpha = 0.50`$; `DIC-N1` $`G_{\max}`$ `-23.8%`; coincidencia exacta `max_diff = 0.0` con Fick en $`\alpha = 1.0`$) manteniendo $`\mathcal{N}_{\text{BLP}} = 0`$, separando `AX:NZM` de la hipótesis abierta `MECH-CAND-002`.

---

### 3.2 Axioma `AX:NAF` — Facilitación Asistida por Ruido (Capa 16)

**Enunciado:**
Cuando un sistema ICE opera bajo una barrera subumbral o un estado oscuro interferencial que atrapa la emergencia $E$, el ruido contextual $`\gamma \ge 0`$ deja de actuar como perturbación puramente erosiva y genera una respuesta unimodal no monótona: existe un nivel óptimo único de ruido $`\gamma^* > 0`$ que maximiza el desempeño funcional $`\eta(\gamma)`$ y sustenta una ventana contextual acotada $`[\gamma_{\min}, \gamma_{\max}]`$ antes del colapso asintótico de Zeno. Al remover la barrera subumbral o el estado oscuro, el sistema revierte a degradación estrictamente monótona con el ruido.

**Formulación matemática e hipótesis exactas (`NoiseAssistedFacilitation.lean`):**

Sea `p : NAFParams` con parámetros reales explícitos $`\eta_0 \in \mathbb{R}`$, $a > 0$, $b > 0$, $`c \ge 0`$ y $d > 0$. El perfil racional unimodal de eficiencia asistida por ruido $`\gamma \ge 0`$ y su contraparte supraumbral puramente erosiva ($`\eta_0 > 0`$, $`\alpha > 0`$) se definen como:

$$
\eta(\gamma) = \eta_0 + \frac{a\,\gamma}{b + c\,\gamma + d\,\gamma^2}, \qquad \gamma^* = \sqrt{\frac{b}{d}}, \qquad \eta_{\text{supra}}(\gamma) = \frac{\eta_0}{1 + \alpha\,\gamma}
$$

Los teoremas probados establecen:

1. **Línea base y ganancia estricta (`T44`, `T45`):** $`\eta(0) = \eta_0`$ y $`\eta(\gamma) > \eta_0`$ para todo $`\gamma > 0`$.
2. **Máximo global único (`T46`):** $`\gamma^* = \sqrt{b/d} > 0`$, $`\eta(\gamma) \le \eta(\gamma^*)`$ para todo $`\gamma \ge 0`$, con desigualdad estricta $`\eta(\gamma) < \eta(\gamma^*)`$ siempre que $`\gamma \ne \gamma^*`$.
3. **Monotonía bilateral (`T47a`, `T47b`):** $`\eta`$ crece estrictamente en $`[0, \gamma^*]`$ (escape de bloqueo / ruptura de estado oscuro) y decrece estrictamente en $`[\gamma^*, \infty)`$ (régimen de Zeno / sobreamortiguamiento).
4. **Colapso asintótico de Zeno (`T48`):** para toda tolerancia $`\varepsilon > 0`$, existe $`\gamma_Z > 0`$ tal que $`\forall \gamma \ge \gamma_Z,\; \eta(\gamma) < \eta_0 + \varepsilon`$.
5. **Ventana contextual acotada (`T49`):** para todo umbral funcional $`\eta_0 < \eta_{\text{req}} < \eta(\gamma^*)`$, existen $`0 < \gamma_{\min} < \gamma^* < \gamma_{\max}`$ tales que $`\forall \gamma \in [\gamma_{\min}, \gamma_{\max}],\; \eta(\gamma) > \eta_{\text{req}}`$.
6. **Frontera supraumbral erosiva (`T50`):** para $`\eta_0, \alpha > 0`$, $`\eta_{\text{supra}}(0) = \eta_0`$, $`\eta_{\text{supra}}(\gamma) < \eta_0`$ para todo $`\gamma > 0`$ y $`\eta_{\text{supra}}`$ es estrictamente decreciente en $`[0, \infty)`$.

**Condiciones de frontera y ablaciones falsadoras obligatorias:**

- *Ablación de ruido nulo ($`\gamma = 0`$ o $`D = 0`$):* el sistema queda atrapado en el estado oscuro o por debajo del umbral de disparo (línea base $`\eta_0`$ o `0` disparos).
- *Ablación de ruido excesivo ($`\gamma \to \infty`$ o $`D_{\text{high}}`$):* colapso de Zeno o pérdida de coherencia de fase que degrada el desempeño hacia la línea base.
- *Ablación supraumbral o sin estado oscuro (`T50`):* al eliminar la barrera subumbral ($`A > A_{\text{th}}`$) o la interferencia destructiva (topología lineal 1D), la facilitación desaparece y el ruido degrada monótonamente el desempeño.
- *Ablación de sumidero/señal:* retirar la captura irreversible ($`\kappa = 0`$) o la señal de entrada ($`A = 0`$) anula la emergencia útil.

**Puentes formales a capas fundacionales:**

- Refina la hipótesis implícita de monotonicidad del acoplamiento ambiental en **Capa 12 (`AX:APC`)** cuando existen barreras subumbrales o estados oscuros.
- Se enlaza formalmente con **Capa 17 (`AX:FSW`)** mediante [`T55` (`fsw_naf_interior_optimum_bridge`)](../formalization/ECIT/FECSubstitution.lean#L317), que proyecta el óptimo unimodal $`\gamma^* = \sqrt{b/d}`$ sobre la coordenada normalizada interior $`\xi_{\text{opt}} \in (0, 1)`$ de una ventana habitable acotada.

**Anclaje dual (Lean 4 + validación bi-dominio):**

- **Teoremas en Lean 4 ([`NoiseAssistedFacilitation.lean`](../formalization/ECIT/NoiseAssistedFacilitation.lean), `8` declaraciones en `Audit.lean`):**
  - `T44`: [`naf_zero_noise_baseline`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L110); `T45`: [`naf_strict_gain_positive_noise`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L118); `T46`: [`naf_unique_optimum_at_sqrt`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L129); `T47a`: [`naf_strictly_increasing_below_opt`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L163); `T47b`: [`naf_strictly_decreasing_above_opt`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L189); `T48`: [`naf_zeno_asymptotic_collapse`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L217); `T49`: [`naf_contextual_window_exists`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L249); `T50`: [`naf_suprathreshold_monotone_degradation`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L328) (más el testigo numérico `nafWitnessParams`).
- **Auditorías empíricas bi-dominio (`calibrated_simulation`):**
  - Dominio cuántico-biológico (`QBP`): [`exp16_enaqt_photosynthesis_pilot_theory_audit.json`](../knowledge/audits/exp16_enaqt_photosynthesis_pilot_theory_audit.json) (`IDEA-018`) — transporte excitónico ENAQT en Liouvilliano 11×11: $`\eta(0) = 0.464 \to \eta(\gamma = 1.63) = 0.870`$ (`+40.7 pp`) $\to$ colapso de Zeno $`\eta(150) = 0.293`$; ablación de sumidero $`\kappa = 0 \to 0.000`$; topología lineal 1D sin estado oscuro exhibe degradación monótona.
  - Dominio neurodinámico (`NEU`): [`exp22_stochastic_resonance_neural_theory_audit.json`](../knowledge/audits/exp22_stochastic_resonance_neural_theory_audit.json) (`IDEA-024`) — neurona FitzHugh–Nagumo subumbral ($`A = 0.08`$): $`D = 0`$ produce `0` disparos, el óptimo $`D_{\text{opt}} = 0.00245`$ alcanza `SNR = 18.37 dB` dentro de `[0.00108, 0.00836]`, y $`D = 0.501`$ cae a `3.19 dB`; en la ablación supraumbral ($`A = 0.28 > A_{\text{th}}`$) el ruido degrada monótonamente `125.74 dB -> 30.18 dB -> 4.20 dB`, y sin señal ($`A = 0`$) `SNR = 1.25 dB` sin pico resonante.

---

### 3.3 Axioma `AX:FSW` — Ventana de Sustitución de Fuente FEC (Capa 17)

**Enunciado:**
La viabilidad emergente $E$ de un sistema ICE sostenido por flujo de energía libre contextual (FEC) no depende de la identidad ontológica de una fuente primaria canónica $`u_1`$ (como la irradiancia solar): al anular $`u_1 = 0`$, una fuente sustituta $`u_2`$ acoplada a un factor de gradiente o aceptor activo ($`\eta_{\text{acc}} > 0`$) preserva la viabilidad triádica dentro de una **ventana habitable bilateral acotada** $`(u_{\min}, u_{\max})`$ con óptimo interior único, colapsando exactamente tanto en régimen sub-umbral ($`u_2 \le u_{\min}`$) como en sobrecarga/toxicidad ($`u_2 \ge u_{\max}`$), así como bajo ablación de fuente o de aceptor.

**Formulación matemática e hipótesis exactas (`FECSubstitution.lean`):**

Sea `S : FECSourceSystem` con acoplamientos $`\kappa_1, \kappa_2 > 0`$, umbral mínimo de mantenimiento $`F_{\min} > 0`$ y cota superior de sobrecarga/colapso $`u_{\max} > 0`$. Se definen el flujo efectivo, el umbral crítico inferior bajo $`u_1 = 0`$ y $`\eta_{\text{acc}} > 0`$, la viabilidad funcional bilateral y la coordenada física normalizada $`\xi \in [0, 1]`$:

$$
F_{\text{eff}}(u_1, u_2, \eta_{\text{acc}}) = \eta_{\text{acc}}(\kappa_1 u_1 + \kappa_2 u_2), \qquad u_{\min} = \frac{F_{\min}}{\eta_{\text{acc}}\,\kappa_2}
$$

$$
V(u_1, u_2, \eta_{\text{acc}}) = \max\lbrace 0,\, F_{\text{eff}}(u_1, u_2, \eta_{\text{acc}}) - F_{\min}\rbrace \cdot \max\left\lbrace 0,\, 1 - \frac{u_2}{u_{\max}}\right\rbrace, \qquad u(\xi) = u_{\min} + \xi\,(u_{\max} - u_{\min})
$$

Bajo la condición de capacidad sustituta suficiente $`F_{\min} < \eta_{\text{acc}}\,\kappa_2\,u_{\max}`$ (con $`\eta_{\text{acc}} > 0`$), los teoremas probados establecen:

1. **Ventana habitable bilateral acotada (`T51`):** $`0 < u_{\min} < u_{\max}`$; para todo $`u_2 \in (u_{\min}, u_{\max})`$ se cumple $`V(0, u_2, \eta_{\text{acc}}) > 0`$; y $`V(0, u_2, \eta_{\text{acc}}) = 0`$ tanto si $`u_2 \le u_{\min}`$ como si $`u_2 \ge u_{\max}`$.
2. **Ablaciones obligatorias de fuente y aceptor (`T52a`, `T52b`):** si $`u_1 = 0 \wedge u_2 = 0`$ o si $`\eta_{\text{acc}} = 0`$, entonces $`F_{\text{eff}} = 0`$ y $`V = 0`$ idénticamente.
3. **Invariancia funcional cross-domain (`T53`):** dados dos sistemas físicos distintos $`(S_1, S_2)`$ en régimen habitable con $`u_1 = 0`$, ambos preservan viabilidad estricta simultánea para toda coordenada normalizada $`\xi \in (0, 1)`$ y colapsan exactamente en $`\xi \le 0`$ y $`\xi \ge 1`$.
4. **Óptimo interior único (`T54`):** existe $`\xi_{\text{opt}} \in (0, 1)`$ cuyo punto $`u_{\text{opt}} = u(\xi_{\text{opt}})`$ maximiza globalmente $`V(0, u_2, \eta_{\text{acc}})`$ sobre todo $`u_2 \in \mathbb{R}`$, con desigualdad estricta para $`u_2 \ne u_{\text{opt}}`$.

**Condiciones de frontera y ablaciones falsadoras obligatorias:**

- *Ablación de fuente sustituta (`T52a`):* con $`u_1 = 0`$ y $`u_2 = 0`$ (p. ej., excentricidad $e = 0$ en `exp20` o flujo $`J_{\mathrm{H_2S}} = 0`$ en `exp28`), la viabilidad colapsa exactamente a cero.
- *Ablación de gradiente/aceptor (`T52b`):* anular $`\eta_{\text{acc}} = 0`$ (p. ej., $`O_{\text{amb}} = 0`$ en `exp28`) colapsa el flujo efectivo y la viabilidad incluso con fuente sustituta abundante.
- *Sobrecarga / frontera superior (`T51`):* superar $`u_{\max}`$ (p. ej., exceso de disipación mareal o toxicidad Haldane + anoxia en $`J = 10.0 \gg J_{\max}`$) colapsa exactamente la viabilidad.
- *Fronteras falsadoras empíricas:* circularización orbital rápida sin resonancia de Laplace en `exp20`; presencia de aceptores anaerobios alternativos (como nitrato) que invaliden la ablación $`O_{\text{amb}} = 0`$, microzonas espaciales 1D/2D estratificadas que extiendan $`J_{\max}`$, o lavado hidrodinámico ($`D > \mu_{\max}`$) en régimen planctónico en `exp28`.

**Puentes formales a capas fundacionales:**

- **Puente con Capa 16 (`AX:NAF`, [`T55` — `fsw_naf_interior_optimum_bridge`](../formalization/ECIT/FECSubstitution.lean#L317)):** si el óptimo unimodal $`\gamma^* = \sqrt{b/d}`$ de un perfil `p : NAFParams` cae en $`(u_{\min}, u_{\max})`$, su coordenada normalizada $`\xi_{\text{opt}} = (\gamma^* - u_{\min})/(u_{\max} - u_{\min}) \in (0, 1)`$ recupera $`\gamma^*`$ vía `fswWindowCoord` y realiza el máximo global único de `nafEfficiency p` en $`[u_{\min}, u_{\max}]`$.
- **Puente con Capa 12 (`PrimaryAxioms` / `AX:APC`, [`T56` — `fsw_apc_local_limit_bridge`](../formalization/ECIT/FECSubstitution.lean#L349)):** invocando [`apc_classical_local_limit`](../formalization/ECIT/PrimaryAxioms.lean#L90), cuando $`M_0 = F_{\text{eff}}(u_1, u_2, \eta_{\text{acc}})`$ y $`M_k = 0`$ para todo $`k \ge 1`$ (límite causal local 0D), la serie multipolar $`\sum_{k=0}^{N} (-1)^k M_k`$ coincide exactamente con $`F_{\text{eff}}`$ y se anula bajo las ablaciones de fuente o aceptor.

**Anclaje dual (Lean 4 + validación bi-dominio):**

- **Teoremas en Lean 4 ([`FECSubstitution.lean`](../formalization/ECIT/FECSubstitution.lean), `7` declaraciones en `Audit.lean`):**
  - `T51`: [`bilateral_habitable_window`](../formalization/ECIT/FECSubstitution.lean#L136); `T52a`: [`zero_source_collapse`](../formalization/ECIT/FECSubstitution.lean#L168); `T52b`: [`zero_acceptor_collapse`](../formalization/ECIT/FECSubstitution.lean#L183); `T53`: [`fec_substitution_invariance`](../formalization/ECIT/FECSubstitution.lean#L201); `T54`: [`interior_optimum_exists`](../formalization/ECIT/FECSubstitution.lean#L240); `T55`: [`fsw_naf_interior_optimum_bridge`](../formalization/ECIT/FECSubstitution.lean#L317); `T56`: [`fsw_apc_local_limit_bridge`](../formalization/ECIT/FECSubstitution.lean#L349) (más los testigos `fswWitnessTidal` y `fswWitnessHydrothermal`).
- **Auditorías empíricas bi-dominio (`calibrated_simulation`):**
  - Dominio astrofísico (`AST`): [`exp20_tidal_europa_habitability_theory_audit.json`](../knowledge/audits/exp20_tidal_europa_habitability_theory_audit.json) (`IDEA-022`) — calentamiento mareal con $`I_{\text{solar}} = 0`$ sostiene océano líquido en Europa ($`h_{\text{ocean}} = 88.91\text{ km}`$, $`H = 0.630`$) y Encélado ($`34.74\text{ km}`$, $`H = 0.432`$) dentro de la ventana de excentricidad $`e \in [0.007498, 0.025777]`$; la ablación $e = 0$ congela por completo ($`h_{\text{ocean}} = 0\text{ km}`$, $H = 0$).
  - Dominio bioquímico/ecológico (`BIO`): [`exp28_hydrothermal_chemosynthesis_fec_theory_audit.json`](../knowledge/audits/exp28_hydrothermal_chemosynthesis_fec_theory_audit.json) (`IDEA-030`) — quimiosíntesis hidrotermal abisal $`\mathrm{H_2S + 2\,O_2}`$ con $`I_{\text{solar}} = 0`$ produce la ventana acotada $`J_{\mathrm{H_2S}} \in [0.00474, 1.6735]\text{ mM d}^{-1}`$ ($`B_{\text{peak}} = 0.0553\text{ mmol C/L}`$, $`\text{FEC}_{\text{peak}} = 9.40\text{ J L}^{-1}\text{ d}^{-1}`$); las tres ablaciones ($`J = 0`$, $`O_{\text{amb}} = 0`$, $`J = 10.0`$) colapsan exactamente $`B^* = 0.000000`$ y `AX:AIC = 0.0000 bits`. El cruce entre `exp20` y `exp28` exhibe picos interiores normalizados $`\xi_{\text{opt}} = 0.526`$ (`AST`) vs `0.633` (`BIO`), Spearman descriptivo `r = 0.8066` e `IoU = 0.5524`.

---

### 3.4 Axioma `AX:MCG` — Compuerta Conjuntiva Mixta (Capa 18)

**Enunciado:**
El umbral contextual mínimo $`C_{\min}`$ de un sistema ICE admite polaridad mixta: una emergencia colectiva $E$ puede requerir simultáneamente la **carencia** de un recurso o integridad por debajo de su umbral ($`N < N_{\text{crit}}`$) y la **presencia** de una señal difusiva por encima de su umbral ($`L > L_{\text{crit}}`$). Esta compuerta conjuntiva mixta $`G_{\text{AND}}(N, L)`$ suprime falsas alarmas en tejido sano donde una compuerta disyuntiva $`G_{\text{OR}}(N, L)`$ dispara, y es **formalmente isomorfa** a una compuerta conjuntiva positiva estándar bajo la involución inversora de orden (mapa de déficit) $`\tilde{N} = N_{\max} - N`$.

**Formulación matemática e hipótesis exactas (`MixedConjunctiveGate.lean`):**

Sea `G : MixedConjunctiveGate` con $`0 < N_{\text{crit}} < N_{\max}`$, $`0 < L_{\text{crit}}`$, cotas de fuga y activación $`0 \le \varepsilon_{\text{off}} < \theta_{\text{act}} < \alpha_{\text{on}}^2`$ ($`0 < \alpha_{\text{on}} \le 1`$), un canal de carencia antítono $`g_{\text{def}} : \mathbb{R} \to [0, 1]`$ (con $`g_{\text{def}}(N) \le \varepsilon_{\text{off}}`$ si $`N \ge N_{\text{crit}}`$ y $`g_{\text{def}}(N) \ge \alpha_{\text{on}}`$ si $`N < N_{\text{crit}}`$) y un canal de señal difusiva monótono $`g_{\text{sig}} : \mathbb{R} \to [0, 1]`$ (con $`g_{\text{sig}}(L) \le \varepsilon_{\text{off}}`$ si $`L \le L_{\text{crit}}`$ y $`g_{\text{sig}}(L) \ge \alpha_{\text{on}}`$ si $`L > L_{\text{crit}}`$). Se definen:

$$
G_{\text{AND}}(N, L) = g_{\text{def}}(N)\,g_{\text{sig}}(L), \qquad G_{\text{OR}}(N, L) = g_{\text{def}}(N) + g_{\text{sig}}(L) - g_{\text{def}}(N)\,g_{\text{sig}}(L)
$$

$$
\tilde{N} = N_{\max} - N, \qquad \tilde{N}_{\text{crit}} = N_{\max} - N_{\text{crit}}, \qquad \tilde{g}_{\text{def}}(\tilde{N}) = g_{\text{def}}(N_{\max} - \tilde{N})
$$

Los teoremas probados establecen:

1. **Supresión bilateral por ablación (`T57a`, `T57b`):** si $`N \ge N_{\text{crit}}`$ (tejido sano, cualquiera sea $L$) o si $`L \le L_{\text{crit}}`$ (ausencia de señal/difusión, cualquiera sea $N$), entonces $`G_{\text{AND}}(N, L) \le \varepsilon_{\text{off}} < \theta_{\text{act}}`$ y la compuerta discreta permanece inactiva.
2. **Eliminación de falsas alarmas `AND` vs `OR` (`T58`):** para todo estado sano con señal supra-umbral ($`N > N_{\text{crit}} \wedge L > L_{\text{crit}}`$), se cumple $`G_{\text{AND}}(N, L) < \theta_{\text{act}} < G_{\text{OR}}(N, L)`$ con brecha mínima $`\alpha_{\text{on}} - \varepsilon_{\text{off}} \le G_{\text{OR}}(N, L) - G_{\text{AND}}(N, L)`$.
3. **Dualidad formal exacta del $`C_{\min}`$ invertido (`T59`):** $`\tilde{N}_{\text{crit}} > 0`$, el mapa $`N \mapsto N_{\max} - N`$ es una involución en $`\mathbb{R}`$, la compuerta discreta mixta $`(N < N_{\text{crit}}) \wedge (L > L_{\text{crit}})`$ es lógicamente equivalente a la compuerta conjuntiva positiva estándar $`(\tilde{N} > \tilde{N}_{\text{crit}}) \wedge (L > L_{\text{crit}})`$, el canal dualizado $`\tilde{g}_{\text{def}}`$ es monótono creciente en $`\tilde{N}`$ y $`G_{\text{AND}}(N, L) = \tilde{g}_{\text{def}}(\tilde{N})\,g_{\text{sig}}(L)`$.
4. **Caracterización del cuadrante mixto activo (`T60`):** $`\theta_{\text{act}} < G_{\text{AND}}(N, L) \iff (N < N_{\text{crit}} \wedge L > L_{\text{crit}})`$, existe siempre un testigo positivo en el cuadrante activo, y todo estado del cuadrante activo domina estrictamente a cualquier estado de los tres cuadrantes suprimidos.

**Condiciones de frontera y ablaciones falsadoras obligatorias:**

- *Ablación de tejido sano / recurso abundante (`T57a`):* elevar $`N \ge N_{\text{crit}}`$ (bien alimentado en `exp11` o $`N_0 = 0.80`$ en `exp29`) debe suprimir la emergencia colectiva incluso en presencia de señal $`L > L_{\text{crit}}`$.
- *Ablación de señal o difusión (`T57b`):* anular la señal ($`q_0 = 0`$), la quimiotaxis ($`\chi = 0`$) o la película/difusión ($`\theta \le 0.16`$ o $`D_L = 0`$) debe colapsar la agregación o el reclutamiento de largo alcance.
- *Ablación lógica `AND` $\to$ `OR` (`T58`):* sustituir la conjunción multiplicativa por una compuerta aditiva/disyuntiva debe disparar falsas alarmas masivas en tejido sano con señal activa.
- *Fronteras falsadoras empíricas:* aclaramiento enzimático extremo de la señal (fosfodiesterasa alta en `exp11`, aclaramiento de LTB4 en `exp29`), subdifusión intersticial extrema (`exp19`) que bloquee la propagación difusiva, o cebado constitutivo (baja cooperatividad de Hill $`n_H \le 1`$ / fuga basal alta $`g_{\text{def}} > 0.3`$ en $`N > N_{\text{crit}}`$) que erosione la separación `AND`/`OR`.

**Puentes formales a capas fundacionales:**

- **Puente con Capa 1 (`Triad.lean`, `T5`) vía [`T59` (`inverted_cmin_duality_iso`)](../formalization/ECIT/MixedConjunctiveGate.lean#L231):** demuestra que la polaridad invertida de carencia no contradice la noción fundacional de contexto mínimo $`C_{\min}(E)`$ ([`Triad.lean#L94`](../formalization/ECIT/Triad.lean#L94)), sino que es exactamente su dual bajo la involución de déficit $`\tilde{N} = N_{\max} - N`$.
- **Puente con Capa 12 (`PrimaryAxioms` / `AX:APC`, [`T61` — `mcg_apc_local_limit_bridge`](../formalization/ECIT/MixedConjunctiveGate.lean#L313)):** invocando [`apc_classical_local_limit`](../formalization/ECIT/PrimaryAxioms.lean#L90) con monopolo $`M_0 = G_{\text{AND}}(N, L)\cdot\Phi`$ ($`\Phi > 0`$) y $`M_k = 0`$ para $`k \ge 1`$, el flujo causal multipolar coincide con $`G_{\text{AND}}(N, L)\cdot\Phi`$, queda estrictamente bajo $`\theta_{\text{act}}\cdot\Phi`$ en cualquiera de las ablaciones ($`N \ge N_{\text{crit}} \vee L \le L_{\text{crit}}`$) y supera $`\theta_{\text{act}}\cdot\Phi`$ si y solo si el sistema opera en el cuadrante mixto activo.

**Anclaje dual (Lean 4 + validación bi-dominio):**

- **Teoremas en Lean 4 ([`MixedConjunctiveGate.lean`](../formalization/ECIT/MixedConjunctiveGate.lean), `6` declaraciones en `Audit.lean`):**
  - `T57a`: [`healthy_tissue_suppression`](../formalization/ECIT/MixedConjunctiveGate.lean#L169); `T57b`: [`zero_signal_suppression`](../formalization/ECIT/MixedConjunctiveGate.lean#L187); `T58`: [`conjunctive_eliminates_false_alarm`](../formalization/ECIT/MixedConjunctiveGate.lean#L207); `T59`: [`inverted_cmin_duality_iso`](../formalization/ECIT/MixedConjunctiveGate.lean#L231); `T60`: [`mixed_quadrant_activation`](../formalization/ECIT/MixedConjunctiveGate.lean#L265); `T61`: [`mcg_apc_local_limit_bridge`](../formalization/ECIT/MixedConjunctiveGate.lean#L313) (más los testigos `mcgWitnessDictyostelium` y `mcgWitnessImmune`).
- **Auditorías empíricas bi-dominio (`calibrated_simulation`):**
  - Dominio multicelular (`DIC`): [`exp11_dictyostelium_multiscale_theory_audit.json`](../knowledge/audits/exp11_dictyostelium_multiscale_theory_audit.json) (`IDEA-013`) — PDE 1D Keller–Segel en *Dictyostelium discoideum* acoplando inanición `BIO-N0 < 0.25` con película hídrica / relevo cAMP `HYD-N2 > 0.16`: contraste espacial `5.8161` y esporas `0.9286`, colapsando a `0.0000` esporas en los controles seco ($`\theta = 0.14 \le 0.16`$), bien alimentado y sin quimiotaxis ($`\chi = 0`$).
  - Dominio inmunológico (`IMM`): [`exp29_immune_cmin_inverted_bridge_theory_audit.json`](../knowledge/audits/exp29_immune_cmin_inverted_bridge_theory_audit.json) (`IDEA-031`) — PDE 1D conservativa de enjambre de neutrófilos ante lesión estéril acoplando déficit metabólico $`N < 0.32`$ con LTB4 difusivo $`L > 0.28`$: masa reclutada `72.83%` ($`U_{\text{peak}} = 4.9991`$), colapso del `99.88%` en tejido sano ($`N_0 = 0.80`$), del `87.55%` sin difusión ($`D_L = 0`$) y del `100.0%` sin señal ($`q_0 = 0`$). Sobre el diagrama de fase 11×11 en la banda de guarda difusiva sana ($`N_0 \ge 0.44`$, $`D_L \ge 0.25`$), `AND` logra `FPR = 0.0%` frente a `OR` con `FPR = 100.0%` (`+100.0 pp`).

---

## 4. Resumen de Anclaje y Referencias Cruzadas

| Axioma | Capa | Teoremas Lean 4 (`Audit.lean`) | Puentes fundacionales | Auditorías bi-dominio (`knowledge/audits/`) |
| :--- | :---: | :--- | :--- | :--- |
| **`AX:NZM`** | 15 | `T40–T43` (`13` declaraciones) | `RelationalTime.lean` (`T1`, `T2`) | [`exp18`](../knowledge/audits/exp18_nonmarkovian_backflow_theory_audit.json) (`QNT`) + contraste [`exp19`](../knowledge/audits/exp19_subdiffusion_crowded_cell_theory_audit.json) (`BIO`) |
| **`AX:NAF`** | 16 | `T44–T50` (`8` declaraciones) | Refina `AX:APC`; puente a Capa 17 vía `T55` | [`exp16`](../knowledge/audits/exp16_enaqt_photosynthesis_pilot_theory_audit.json) (`QBP`) + [`exp22`](../knowledge/audits/exp22_stochastic_resonance_neural_theory_audit.json) (`NEU`) |
| **`AX:FSW`** | 17 | `T51–T56` (`7` declaraciones) | Capa 16 (`T55`) + Capa 12 `AX:APC` (`T56`) | [`exp20`](../knowledge/audits/exp20_tidal_europa_habitability_theory_audit.json) (`AST`) + [`exp28`](../knowledge/audits/exp28_hydrothermal_chemosynthesis_fec_theory_audit.json) (`BIO`) |
| **`AX:MCG`** | 18 | `T57–T61` (`6` declaraciones) | Dualidad `C_min` (`Triad`, `T59`) + Capa 12 `AX:APC` (`T61`) | [`exp11`](../knowledge/audits/exp11_dictyostelium_multiscale_theory_audit.json) (`DIC`) + [`exp29`](../knowledge/audits/exp29_immune_cmin_inverted_bridge_theory_audit.json) (`IMM`) |

- **Extensión a dinámica de cadenas ICE (Sección 7):** [`theory/cadenas_ice/cadenas_ice.md`](./cadenas_ice/cadenas_ice.md)
- **Adenda de trazabilidad Zenodo vs. ECIT v4:** [`docs/ECIT_V4_ADDENDUM.md`](../docs/ECIT_V4_ADDENDUM.md)
- **Auditoría formal completa (`95` declaraciones, `0 sorryAx`):** [`formalization/ECIT/Audit.lean`](../formalization/ECIT/Audit.lean)
