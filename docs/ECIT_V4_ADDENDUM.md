# ECIT v4 — Adenda Técnica, Trazabilidad de Versiones y Auditoría Epistémica

Este documento establece el corte formal y empírico entre el **paper fundacional publicado en Zenodo** ([`10.5281/zenodo.15015350`](https://doi.org/10.5281/zenodo.15015350), línea base v3: Capas 1–14) y la **extensión abierta ECIT v4** desarrollada en GitHub (`main`: Capas 15–18, 95 declaraciones auditadas en Lean 4 y 22 experimentos auditados).

Para preservar el rigor metodológico, todas las afirmaciones de esta adenda se clasifican explícitamente en cuatro niveles epistémicos disjuntos:

1. **Teoremas formales (Lean 4):** resultados deductivos compilados con Mathlib y auditados en [`formalization/ECIT/Audit.lean`](../formalization/ECIT/Audit.lean) con `0 sorryAx` y `0` axiomas propios (solo axiomas estándar de Lean/Mathlib).
2. **Simulaciones numéricas calibradas (`calibrated_simulation`):** integraciones ODE/PDE/Liouvillianas reproducibles con ablaciones negativas obligatorias y chequeos de convergencia numérica.
3. **Evaluaciones empíricas en LLMs locales reales (`empirical_local_llm_*`) y auditorías textuales offline:** mediciones sobre pesos reales locales (`gemma4:12b`, `qwen3.8:27b` vía `llama-server` / Ollama) con intervalos de confianza bootstrap al 95% y ablaciones de permutación/desarreglo.
4. **Hipótesis abiertas y proxies refutados (`candidate_mechanism`):** mecanismos en observación (`MECH-CAND-002`, `MECH-CAND-006`) o explícitamente descartados por falsación empírica (`MECH-CAND-004`).

---

## 1. Corte de versión y trazabilidad (Zenodo vs. ECIT v4)

| Dimensión | Paper fundacional en Zenodo (`10.5281/zenodo.15015350`, v3) | Extensión abierta ECIT v4 en GitHub (`main`) | Nivel epistémico |
| :--- | :--- | :--- | :--- |
| **Capas formales Lean 4** | Capas 1–14 (`T1–T39`) | Capas 1–18 (**+4 capas nuevas: Capas 15–18**, `T40–T61`) | Teorema formal (Lean 4) |
| **Declaraciones en `Audit.lean`** | **61** declaraciones (`0 sorryAx`, `0` axiomas custom) | **95** declaraciones (`61` fundacionales + `34` nuevas; `0 sorryAx`, `0` axiomas custom) | Teorema formal (Lean 4) |
| **Módulos en `ECIT.lean`** | 15 módulos de dominio + `Audit.lean` | 19 módulos de dominio + `Audit.lean` (`20` imports totales) | Teorema formal (Lean 4) |
| **Catálogo de mecanismos** | Núcleo fundacional (`AX:MRU`, `AX:RQA`, `AX:APC`, `AX:AAS`, `AX:ETA`, `AX:PCP`, `AX:AIC`, `AX:TAU`, `AX:ARS`, `AX:AUH`, `CH:*`) | **22 mecanismos** (`1` meta-axioma, `2` primarios, `11` secundarios, `5` de cadena, `3` candidatos en watchlist) en [`knowledge/mechanisms_catalog.json`](../knowledge/mechanisms_catalog.json) | Contrato KB / taxonomía |
| **Auditoría empírica y grafo bipartito** | Prototipos iniciales (`IDEA-001` a `IDEA-007`), sin grafo bipartito JSON/CI | **22 experimentos auditados** (`exp09`–`exp30`, `11` cadenas ICE), **94 aristas tipadas**, **`orphans=0`**, `12` mecanismos bajo tensión (`REFINED`/`DISMISSED`) en [`docs/ECIT_MECHANISM_GRAPH.md`](./ECIT_MECHANISM_GRAPH.md) | Simulación calibrada + empírico LLM |
| **Métrica `AX:AIC`** | Estimador 1D basado en cota AM–GM (dependiente de unidades SI) | Correlación total triádica adimensional de rangos normales + nulo circular (`200` surrogates) en [`experiments/ecit_metrics.py`](../experiments/ecit_metrics.py) | Estadístico / calibrado |
| **Verificación continua (CI)** | `lean.yml`, `python-ci.yml`, `physics-stress-batch.yml` | + `ecit-quality-gates.yml` (4 gates automáticos) y `rebuild-mechanism-graph.yml` | Reproducibilidad CI |

### Regla de promoción de axiomas en ECIT v4

Los nuevos axiomas secundarios incorporados en ECIT v4 (`AX:NZM`, `AX:NAF`, `AX:FSW` y `AX:MCG`) **no fueron postulados *a priori* fuera del paper fundacional**. Cada extensión siguió un protocolo auditable de cuatro etapas:

1. **Detección de brecha o patrón candidato (`MECH-CAND-*`):** un experimento con ablaciones controladas exhibe una conducta estructural no capturada por las Capas 1–14.
2. **Validación bi-dominio independiente:** antes de promover un candidato a axioma secundario, el mecanismo debe reproducirse en dos dominios físicos/dinámicos independientes (o, en el caso de frontera no-markoviana `AX:NZM`, contrastarse explícitamente contra memoria positiva sin reflujo en un segundo dominio).
3. **Auditoría adversarial Red-Team (`knowledge/audits/*_theory_audit.json`):** verificación de ablaciones negativas obligatorias, límites de falsación y registro explícito de tensiones (`REFINED` o `DISMISSED`).
4. **Formalización compatible en Lean 4:** prueba constructiva sin `sorryAx` ni axiomas propios, conectada explícitamente mediante teoremas puente a las capas fundacionales (`RelationalTime`, `PrimaryAxioms`, `Triad`).

---

## 2. Nuevas capas formales en Lean 4 (Capas 15–18)

Todas las declaraciones listadas en la tabla siguiente son **teoremas formales** compilados en Lean 4 (`0 sorryAx`, `0` axiomas custom). Los experimentos asociados corresponden a **simulaciones numéricas calibradas** (`calibrated_simulation`) que motivan e instancian físicamente cada teorema, sin confundir validación numérica con demostración deductiva.

> **Referencias teóricas canónicas en `theory/`:** para las declaraciones axiomáticas formales completas, el glosario literal EN/ES y el anclaje dual Lean 4 / auditorías bi-dominio, véase [`theory/ecit_v4_secondary_axioms.md`](../theory/ecit_v4_secondary_axioms.md); para su impacto sobre la dinámica de componentes $I$, $C$ y $E$ en cadenas, véase la Sección 7 de [`theory/cadenas_ice/cadenas_ice.md`](../theory/cadenas_ice/cadenas_ice.md).

| Capa | Módulo Lean 4 | Axioma (origen) | Rango y conteo en `Audit.lean` | Puentes a capas fundacionales | Dominios independientes (`calibrated_simulation`) |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **15** | [`NonMarkovianMemory.lean`](../formalization/ECIT/NonMarkovianMemory.lean) | `AX:NZM` (brecha `IDEA-020`) | `T40–T43` (`13` declaraciones) | `RelationalTime.lean` (`relationalTime_strictMono`, `relationalTime_bounds`) | `exp18` (`QNT`, backflow BLP) + contraste `exp19` (`BIO`, subdifusión Caputo sin backflow) |
| **16** | [`NoiseAssistedFacilitation.lean`](../formalization/ECIT/NoiseAssistedFacilitation.lean) | `AX:NAF` (desde `MECH-CAND-001`) | `T44–T50` (`8` declaraciones) | Refina monotonicidad de `AX:APC` en régimen subumbral; enlazado con Capa 17 (`T55`) | `exp16` (`QBP`, ENAQT cuántico) + `exp22` (`NEU`, resonancia estocástica FitzHugh–Nagumo) |
| **17** | [`FECSubstitution.lean`](../formalization/ECIT/FECSubstitution.lean) | `AX:FSW` (desde `MECH-CAND-003`) | `T51–T56` (`7` declaraciones) | Capa 16 (`AX:NAF` vía `T55`) y Capa 12 (`PrimaryAxioms` / `AX:APC`, `apc_classical_local_limit` vía `T56`) | `exp20` (`AST`, calentamiento mareal Europa/Encélado) + `exp28` (`BIO`, quimiosíntesis hidrotermal abisal) |
| **18** | [`MixedConjunctiveGate.lean`](../formalization/ECIT/MixedConjunctiveGate.lean) | `AX:MCG` (desde `MECH-CAND-005`) | `T57–T61` (`6` declaraciones) | Dualidad con compuerta conjuntiva positiva estándar (`T59`, `Triad`) y Capa 12 (`PrimaryAxioms` / `AX:APC` vía `T61`) | `exp11` (`DIC`, agregación en *Dictyostelium*) + `exp29` (`IMM`, enjambre de neutrófilos) |

### Detalle por capa

- **Capa 15 — Memoria Contextual No-Markoviana (`NonMarkovianMemory.lean`, `AX:NZM`):**
  - *Teoremas formales (`13` en `Audit.lean`):* caracterización exacta de la medida de Breuer–Laine–Piilo (`T40`: `blpMeasure_nonneg`, `blpMeasure_eq_zero_of_nonpos`, `blpMeasure_pos_of_exists_pos`, `blpMeasure_eq_zero_iff`); recuperación de monotonicidad y $`N = 0`$ en el límite markoviano (`T41`: `nz_nonneg_kernel_integral_nonneg`, `markovian_limit_monotone_and_zero_blp`, `markovian_gksl_limit_zero_blp`); aparición de ventanas de reflujo con $`N > 0`$ bajo núcleos de Nakajima–Zwanzig que cambian de signo o tasas $`\gamma(t) < 0`$ (`T42`: `sign_changing_kernel_neg_integral`, `local_backflow_window_and_pos_blp`, `negative_decay_rate_enables_backflow`, `nz_memory_backflow_pos_blp`); y **Teorema de Separación Compuesto–Reducido** (`T43`: `composite_reduced_separation`, `composite_reduced_separation_nz`), que demuestra que aun con reflujo local en el subsistema reducido (`N_S > 0`), el tiempo relacional del sistema compuesto $`\tau_{S+E}(t)`$ definido en `RelationalTime.lean` sigue siendo estrictamente monótono y acotado.
  - *Instanciación y contraste (`calibrated_simulation`):* en `exp18` (`QNT`, pseudomodo Jaynes–Cummings 4×4 con $`\gamma_0/\lambda = 20`$), la medida BLP alcanza $`N = 1.1882`$ con $`\gamma(t) < 0`$ en el `44.6%` del horizonte, colapsando exactamente a $`N = 0.0000`$ en las ablaciones de baño plano GKSL y acoplamiento débil. En contraste, `exp19` (`BIO`, subdifusión fraccional de Caputo en biofilmes EPS y citoplasmas hacinados) demuestra que una cola temporal ley de potencia estrictamente positiva (`86.2x`) desplaza los umbrales colectivos (`BIO-N1` $`S_{\text{crit}}`$ `+49.0%` en $`\alpha = 0.60`$ y `+66.8%` en $`\alpha = 0.50`$; `DIC-N1` $`G_{\max}`$ `-23.8%`; coincidencia exacta `max_diff = 0.0` con Fick en $`\alpha = 1.0`$) manteniendo $`N = 0`$, lo que separa formalmente la memoria oscilatoria (`AX:NZM`) de la hipótesis abierta de memoria positiva de cola pesada (`MECH-CAND-002`).

- **Capa 16 — Facilitación No-Monotónica Asistida por Ruido (`NoiseAssistedFacilitation.lean`, `AX:NAF`):**
  - *Teoremas formales (`8` en `Audit.lean`):* para el perfil unimodal racional $`\eta(\gamma) = \eta_0 + (a\gamma)/(b + c\gamma + d\gamma^2)`$ ($`a, b, d > 0`$, $`c \ge 0`$), se prueban la línea base sin ruido (`T44`, `naf_zero_noise_baseline`), la ganancia estricta para todo ruido positivo (`T45`, `naf_strict_gain_positive_noise`), la unicidad del máximo global en $`\gamma^* = \sqrt{b/d}`$ (`T46`, `naf_unique_optimum_at_sqrt`), la monotonía estricta creciente en $`[0, \gamma^*]`$ y decreciente en $`[\gamma^*, \infty)`$ (`T47a`, `naf_strictly_increasing_below_opt`; `T47b`, `naf_strictly_decreasing_above_opt`), el colapso asintótico de Zeno (`T48`, `naf_zeno_asymptotic_collapse`), la existencia de ventana contextual acotada para cualquier umbral interior (`T49`, `naf_contextual_window_exists`) y la regresión a degradación estrictamente monótona sin barrera subumbral ni estado oscuro (`T50`, `naf_suprathreshold_monotone_degradation`), junto al testigo constructivo `nafWitnessParams`.
  - *Soporte bi-dominio (`calibrated_simulation`):* promovido desde `MECH-CAND-001` tras validación en `exp16` (`QBP`, ENAQT sobre Liouvilliano 11×11: $`\eta(0) = 0.464 \to \eta(\gamma = 1.63) = 0.870`$, `+40.7 pp`, antes del colapso de Zeno $`\eta(150) = 0.293`$; sumidero $`\kappa = 0 \to 0.000`$) y `exp22` (`NEU`, neurona excitable FitzHugh–Nagumo subumbral $`A = 0.08`$: $`D = 0`$ produce `0` disparos, el óptimo $`D_{\text{opt}} = 0.00245`$ alcanza `SNR = 18.37 dB` dentro de la ventana `[0.00108, 0.00836]`, y $`D = 0.501`$ cae a `3.19 dB`; en la ablación supraumbral $`A = 0.28 > A_{\text{th}}`$ el ruido degrada monótonamente `125.74 dB -> 30.18 dB -> 4.20 dB`, verificando la frontera de `T50`).

- **Capa 17 — Sustitución de Fuente FEC Preservando Ventana Habitable (`FECSubstitution.lean`, `AX:FSW`):**
  - *Teoremas formales (`7` en `Audit.lean`):* bajo fuente primaria nula ($`u_1 = 0`$) y aceptor/gradiente activo ($`\eta_{\text{acc}} > 0`$), se demuestran la existencia de ventana habitable bilateral acotada con colapso exacto fuera de $`(u_{\min}, u_{\max})`$ (`T51`, `bilateral_habitable_window`), el colapso idéntico por ablación de fuentes (`T52a`, `zero_source_collapse`) y de aceptor (`T52b`, `zero_acceptor_collapse`), la invariancia funcional cross-domain sobre la coordenada normalizada $`\xi \in (0, 1)`$ (`T53`, `fec_substitution_invariance`), la existencia y unicidad de óptimo interior (`T54`, `interior_optimum_exists`), el puente hacia el óptimo unimodal de Capa 16 (`T55`, `fsw_naf_interior_optimum_bridge`) y el puente hacia el límite causal local de Capa 12 `AX:APC` (`T56`, `fsw_apc_local_limit_bridge`, usando `apc_classical_local_limit`), con testigos bi-dominio `fswWitnessTidal` y `fswWitnessHydrothermal`.
  - *Soporte bi-dominio (`calibrated_simulation`):* promovido desde `MECH-CAND-003` tras validación en `exp20` (`AST`, calentamiento mareal en Europa $`h_{\text{ocean}} = 88.91\text{ km}`$, $`H = 0.630`$ y Encélado $`34.74\text{ km}`$, $`H = 0.432`$ con $`I_{\text{solar}} = 0`$, ventana de excentricidad $`e \in [0.007498, 0.025777]`$, congelación completa en $`e = 0`$) y `exp28` (`BIO`, quimiosíntesis hidrotermal abisal $`\mathrm{H_2S + 2\,O_2}`$ con $`I_{\text{solar}} = 0`$, ventana $`J_{\mathrm{H_2S}} \in [0.004739, 1.673541]\text{ mM d}^{-1}`$, $`B_{\text{peak}} = 0.0553\text{ mmol C/L}`$, colapso exacto $`B^* = 0.000000`$ en $`J = 0`$, $`O_{\text{amb}} = 0`$ y sobrecarga $`J = 10.0`$). El cruce topológico entre `exp20` y `exp28` exhibe picos normalizados interiores $`\xi_{\text{opt}} = 0.526`$ (`AST`) vs `0.633` (`BIO`), Spearman descriptivo `r = 0.8066` e `IoU = 0.5524`.

- **Capa 18 — Compuerta Conjuntiva Mixta por Carencia y Presencia (`MixedConjunctiveGate.lean`, `AX:MCG`):**
  - *Teoremas formales (`6` en `Audit.lean`):* para $`G_{\mathrm{AND}}(N, L) = g_{\text{def}}(N)\cdot g_{\text{sig}}(L)`$ con $`g_{\text{def}}`$ antítono en $`N`$ y $`g_{\text{sig}}`$ monótono en $`L`$, se demuestran la supresión en tejido sano $`N \ge N_{\text{crit}}`$ (`T57a`, `healthy_tissue_suppression`), la supresión en ausencia de señal $`L \le L_{\text{crit}}`$ (`T57b`, `zero_signal_suppression`), la separación estricta entre `AND` y `OR` frente a falsas alarmas con brecha mínima $`\alpha_{\text{on}} - \varepsilon_{\text{off}}`$ (`T58`, `conjunctive_eliminates_false_alarm`), la **dualidad de polaridad del $`C_{\min}`$ invertido** (`T59`, `inverted_cmin_duality_iso`, mostrando que la involución de déficit $`\tilde{N} = N_{\max} - N`$ convierte la compuerta mixta en una compuerta conjuntiva positiva estándar con canal dualizado monótono), la caracterización exacta del cuadrante mixto activo (`T60`, `mixed_quadrant_activation`) y el **puente con Capa 12 `AX:APC`** (`T61`, `mcg_apc_local_limit_bridge`, conectando el monopolo $`M_0 = G_{\mathrm{AND}}(N, L)\cdot\Phi`$ con `apc_classical_local_limit`), junto a los testigos `mcgWitnessDictyostelium` y `mcgWitnessImmune`.
  - *Soporte bi-dominio (`calibrated_simulation`):* promovido desde `MECH-CAND-005` tras validación en dos PDE biofísicas independientes: `exp11` (`DIC`, *Dictyostelium discoideum*, inanición `BIO-N0 < 0.25` y película hídrica/relevo cAMP `HYD-N2 > 0.16`: contraste espacial `5.8161` y esporas `0.9286`, colapsando a `0.0000` esporas en controles seco, bien alimentado y $`\chi = 0`$) y `exp29` (`IMM`, enjambre de neutrófilos ante lesión estéril: déficit metabólico $`N < 0.32`$ y LTB4 difusivo $`L > 0.28`$, masa reclutada `72.83%`, colapso `99.88%` en tejido sano $`N_0 = 0.80`$, `87.55%` sin difusión $`D_L = 0`$ y `100.0%` sin señal $`q_0 = 0`$; sobre el diagrama de fase 11×11 en banda de guarda difusiva sana, `AND` logra `FPR = 0.0%` frente a `OR` con `FPR = 100.0%`, brecha `+100.0 pp`).

### Reclasificación arquitectónica de `AX:MRU` (`meta_axiom`)

En [`knowledge/mechanisms_catalog.json`](../knowledge/mechanisms_catalog.json), `AX:MRU` (Meta-Axioma de Universalidad Relacional, respaldado formalmente en `Triad.lean#L49, #L62, #L82, #L94`) fue reclasificado como `layer: "meta_axiom"`. Esta decisión refleja su papel real en la teoría: no es un axioma secundario refutable por un único experimento aislado ni un axioma huérfano sin evidencia, sino el principio transversal de descomposición triádica ICE que recibe cobertura inductiva acumulada de los **22 experimentos auditados en las 11 cadenas** (`AST, BIO, CHM, DIC, FOR, HYD, IMM, NEU, QBP, QNT, TEEA`), cerrando el grafo bipartito con `orphans = 0`.

---

## 3. Autocorrecciones documentadas y falsaciones honestas

Uno de los cambios centrales de ECIT v4 es registrar explícitamente qué proxies fallaron al someterse a pruebas adversariales y qué correcciones matemáticas o empíricas se introdujeron.

### 3.1 Reemplazo del estimador `AX:AIC` tautológico (`experiments/ecit_metrics.py`)

El estimador heredado 1D basado en razones de varianza (`compute_aic_bits_1d`) era tautológicamente mayor o igual a $`\log_2(3)`$ por la desigualdad AM–GM y dependía de las unidades SI elegidas para cada canal. En [`experiments/ecit_metrics.py`](../experiments/ecit_metrics.py) se reemplazó por `compute_triadic_aic_bits`, que transforma cada serie $`(I, C, E)`$ a puntajes de rangos normales de Van der Waerden (invariantes ante escalas SI y transformaciones monótonas crecientes con error $< 10^{-12}$) y calcula la correlación total triádica sobre su matriz de correlación $`R_S`$:

$$
I_{\mathrm{ICE}} = -\frac{1}{2}\log_2\det\bigl(R_S + 10^{-12} I_3\bigr) \quad [\text{bits}]
$$

calibrada frente a una distribución nula de `200` desplazamientos circulares independientes sobre $`I`$ y $`C`$ (preservando la autocorrelación interna de cada canal).

- **Efecto sobre `exp14` (`AST`, `DISMISSED` en `AX:AIC`):** el macro-hub astronómico Sol–Tierra–Luna arrojaba un artefacto de `9.0505 bits` bajo el proxy AM–GM por mezclar irradiancia ($`\mathrm{W/m^2}`$) y marea ($`\mathrm{m}`$). Con el estimador adimensional de rangos normales + nulo circular, la señal colapsa a `aic_bits = 0.0305` frente a `null_p95 = 0.0256` (`excess_bits = 0.0048`, `min_pair_corr = 0.0037`, `triadic_coupled = False`), provocando la caída explícita de `AX:AIC` a `DISMISSED` en `exp14` y confirmando que los tres forzamientos orbitales son independientes mientras el hub mantiene `PASS` en `AX:ETA` y `CH:CONTEXT_COLLAPSE`.
- **Contraste en sistemas genuinamente acoplados (`calibrated_simulation`):** el nuevo estimador confirma acoplamiento triádico significativo en `exp10` (`BIO`: `3.6468 bits` vs `null_p95 = 0.7434`, `excess_bits = 2.9034`, `p = 0.0050`) y `exp23` (`CHM`, Brusselator reversible, `250` surrogates: `3.4949 bits`, `excess_bits = 2.2085`, `p = 0.0040`, colapsando a `0.0 bits` en equilibrio $`\Delta\mu = 0`$), al tiempo que expuso límites de dominio en señales estrictamente monocromáticas (`exp22`), redundancia intra-familia (`exp27`) y pisos de ruido en PDEs (`exp29`).

### 3.2 Arco empírico completo de TEEA (`exp21`, `exp24`–`exp27`, `exp30`)

A diferencia de las simulaciones calibradas de las Capas 15–18, el arco TEEA corresponde a **evaluaciones empíricas reales** sobre texto y LLMs locales, separando limpiamente qué proxies fueron refutados y qué señales sobrevivieron bajo control adversarial.

| Experimento (`IDEA`) | Nivel epistémico y diseño | Resultado principal (métricas e IC 95%) | Veredicto sobre proxy / mecanismos |
| :--- | :--- | :--- | :--- |
| **`exp21`** (`IDEA-023`) | Auditoría textual offline TF-IDF (`N=48`) | Baseline estático `AUROC = 0.9983` supera a TEEA perturbado (`Pure Instability = 0.1267`; `Stance+Pert Dual = 0.7517`, $`\Delta = -0.1667`$, IC 95% `[-0.3242, -0.0342]`); `T20` invertido (`gap = -0.9583`) | **`MECH-CAND-004`: `DISMISSED` (1.ª refutación)** — invariancia vacua de distribuciones planas |
| **`exp24`** (`IDEA-026`) | LLM local real `gemma4:12b` saturado (`N=48`) | Exactitud estática `100.0%` (`0` errores); $`\Delta\text{AUROC} = +0.0000`$ (`[+0.0000, +0.0000]`); `R_epist` solo `AUROC = 0.4410`, `FPR = 8.33%` sobre verdades | **`MECH-CAND-004`: `DISMISSED` (2.ª refutación)** — efecto techo + pedantería técnica en `P4`/`P1` |
| **`exp25`** (`IDEA-027`) | LLM local real `gemma4:12b` no saturado (`N=60`, `Acc = 81.7%`, `11` errores HC, `P4` simétrico `gap = 0.0000`) | $`\Delta\text{AUROC} = +0.0529`$ (`[-0.1290, +0.2384]`); `recall = 54.55%` vs `FPR = 46.94%`; **`5/11` (`45.5%`) errores invariantes (`R_epist = 0.0000`)**; confianza verbal colapsada a **`1.00` en `300/300` respuestas** (`AX:AIC = 0.0000 bits`) | **`MECH-CAND-004`: `DISMISSED` (3.ª refutación)**; **`AX:AIC`: `DISMISSED`** en confianza verbal |
| **`exp26`** (`IDEA-028`) | LLMs locales reales con logprobs de tokens (`gemma4:12b` vs `qwen3.8:27b`, `N=60`, `300/300` Vulkan) | Logprobs rescatan calibración (`u_tok,A = 0.6994` vs `0.5000`, $`\Delta = +0.1972`$ `[+0.0343, +0.3498]`); $`D_{\mathrm{JS}}(A \Vert B)`$ logra `AUROC = 0.8108` en `Err_A` ($`\Delta`$ vs `exp25` `= +0.3098` `[+0.1901, +0.4165]`) y `0.8178` en `Err_B` (`|p_A - p_B| = 0.8400`); captura `6/7` (`85.7%`) errores 0-flip; `AX:AIC = 0.8574 bits` (`p = 0.0033`) | **`MECH-CAND-006`: `NEW_MECHANISM`** (divergencia cross-family `T10`); `MECH-CAND-004` sigue `DISMISSED` |
| **`exp27`** (`IDEA-029`) | Escala `N=200` + control misma familia (`gemma4:12b` vs `gemma4:12b-P0_alt` vs `qwen3.8:27b`, `600/600` Vulkan) | $`D_{\mathrm{JS}}(A \Vert B)`$ supera al control intra-familia en `Err_A` (`0.8000` vs `0.6831`, $`\Delta = +0.1162`$ `[+0.0116, +0.2268]`) y `Err_B` (`0.8241` vs `0.6270`, $`\Delta = +0.1995`$ `[+0.0957, +0.3056]`); **captura `20/31` (`64.5%`) vs `3/31` (`9.7%`) errores ciegos intra-familia**; Platt CV-5 reduce **ECE en `-63%`** (`0.1767 -> 0.0647`, Brier `0.1743 -> 0.1348`); frente a `u_tok,A` (`0.7301`), $`\Delta = +0.0706`$ `[-0.0277, +0.1723]` roza 0 por `17` errores compartidos (`Jaccard_AB = 0.2742` vs `Jaccard_AAc = 0.5636`) | **`MECH-CAND-006`: `REFINED`** (hipótesis abierta acotada; requiere `N_families >= 3` o CoT); `MECH-CAND-004` reconfirmado `DISMISSED` |
| **`exp30`** (`IDEA-032`, cierre `IDEA-003`) | Estrés holográfico OOD (`30` casos: `10` leyes ontológicas, `10` convenciones culturales, `10` mitos frágiles; `240/240` Vulkan) | Ortogonalidad limpia: estrés intra-modelo $`F(C_{dV})`$ separa `cultural > ontological` ($`F_A`$ $`\Delta\mu = +0.3620`$ `[+0.1398, +0.5921]`, `AUROC = 0.8900 [0.73, 1.00]`, `F_A_ood = 0.9400 [0.82, 1.00]`; $`F_B`$ $`\Delta\mu = +0.2278`$ `[+0.0535, +0.4074]`, `AUROC = 0.6800 [0.40, 0.91]`; top-5 de `F_mean` son `5/5` convenciones culturales), mientras $`D_{\mathrm{JS}}(A \Vert B)`$ bajo $`dV_2`$ se invierte (`AUROC = 0.1200 [0.00, 0.32]`, `p_two = 0.0046`) señalando fronteras ontológicas (`ont_08`, `ont_04`, `ont_07`, `ont_06`). `fragile_myth` saturado en piso ($`p(dV_0) \approx 0`$) | **`AX:ARS`, `AX:AUH`, `AX:AIC`, `CH:CONTEXT_COLLAPSE`, `MECH-CAND-006`: `REFINED`** — disocia contingencia cultural de fragilidad de sustrato |

Las ablaciones negativas de `exp26`, `exp27` y `exp30` confirman ausencia de artefactos de pipeline: en `exp26`/`exp27` el control $`D_{\mathrm{JS}}(A, A)`$ colapsa exactamente a `0.00e+00` (`AUROC = 0.5000`, `AX:AIC = 0.0000 bits`) y los `500` desarreglos cruzados caen al nivel de azar (`0.4851` en `exp26`, `0.4806` en `exp27`); en `exp30` la deformación nula ($`dV_k = dV_0`$) colapsa con `max_diff = 0.0` y `AX:AIC = 0.0000 bits`, y los `500` desarreglos cruzados reducen `F_mean` de `0.7000` a `0.3919 [0.1648, 0.63]`.

---

## 4. Arquitectura de verificación, reproducibilidad y CI

La extensión ECIT v4 opera sobre una cadena automatizada de verificación continua definida en `.github/workflows/`:

1. **Cuatro gates automáticos de calidad ([`.github/workflows/ecit-quality-gates.yml`](../.github/workflows/ecit-quality-gates.yml)):**
   - **Gate 1 (`scripts/lint_github_math.py --strict`):** valida compatibilidad GitHub Flavored Markdown + MathJax en `theory/`, `paper/`, `docs/` y `examples/`, bloqueando errores de delimitadores inline, bloques `$$` mal cerrados o comandos LaTeX crudos fuera de modo matemático.
   - **Gate 2 (`scripts/audit_ecit_kb.py --strict`):** audita el contrato integral de la base de conocimiento (`knowledge/wiki_ice_graph.json`, `primitives.json`, `mechanisms_catalog.json`, `audits/*_theory_audit.json` y enlaces verificados a archivos Lean).
   - **Gate 3 (`scripts/discover_ice_patterns.py`, v2 / `SCHEMA_VERSION = 2.0.0`):** motor determinista sin dependencias externas que calcula isomorfismos estructurales ponderados por IDF, gemelos empíricos (con control positivo interno `exp16 <-> exp22`), oportunidades de investigación, brechas de escala y hubs.
   - **Gate 4 (`scripts/validate_research_queue.py --strict --next-ids` + `scripts/build_mechanism_graph.py --strict`):** verifica la integridad atómica de la cola de investigación y la consistencia del grafo bipartito (incluyendo `--check` en `main` para garantizar sincronización exacta de los artefactos comprometidos).
2. **Compilación formal en Lean 4 ([`.github/workflows/lean.yml`](../.github/workflows/lean.yml)):** descarga caché de Mathlib (`lake exe cache get`) y compila el paquete completo (`lake build`), verificando las `95` declaraciones de `formalization/ECIT/Audit.lean` con `0 sorryAx` y `0` axiomas propios.
3. **Reconstrucción sincronizada del grafo ([`.github/workflows/rebuild-mechanism-graph.yml`](../.github/workflows/rebuild-mechanism-graph.yml)):** al modificarse `knowledge/audits/**`, `knowledge/mechanisms_catalog.json`, `knowledge/queue/**` o `scripts/build_mechanism_graph.py` en la rama `experiments`, regenera y commitea automáticamente `knowledge/mechanism_graph.json`, `docs/ECIT_MECHANISM_GRAPH.md` y `docs/ecit_mechanism_graph.html` antes de su integración a `main`.

---

## 5. Cómo citar (baseline Zenodo vs. extensión ECIT v4 en GitHub)

- **Cite el DOI publicado en Zenodo (`10.5281/zenodo.15015350`)** cuando haga referencia al marco fundacional ICE, el funcional de persistencia contextual $`\mathcal{R}(t)`$, el corpus teórico base o las **Capas 1–14 (`T1–T39`, 61 declaraciones en Lean 4)**.
- **Referencie conjuntamente la extensión abierta ECIT v4 en GitHub (`cjtore/ECIT`, rama `main`)** cuando cite las **Capas 15–18 (`T40–T61`, 95 declaraciones)**, los axiomas promovidos (`AX:NZM`, `AX:NAF`, `AX:FSW`, `AX:MCG`), el estimador adimensional `AX:AIC`, la base de `22` experimentos auditados o el arco empírico TEEA/T10 (`exp21`, `exp24`–`exp27`, `exp30`), indicando la fecha de acceso o hash de commit hasta la publicación del próximo release / *Companion Technical Note* en Zenodo.

```bibtex
@misc{briatore2025ecit,
  author       = {Briatore, C{\'e}sar Jacinto},
  title        = {Emergent Contextual Invariance Theory (ECIT): Unifying Framework for Natural Laws and Complexity},
  year         = {2025},
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.15015350},
  url          = {https://doi.org/10.5281/zenodo.15015350}
}

@misc{briatore2026ecitv4,
  author       = {Briatore, C{\'e}sar Jacinto},
  title        = {ECIT v4 Open Verification Extension (Lean 4 Layers 15--18, Audited Mechanism Graph and Empirical TEEA/T10 Benchmarks)},
  year         = {2026},
  howpublished = {GitHub repository (\texttt{main}, pre-release companion to DOI 10.5281/zenodo.15015350)},
  url          = {https://github.com/cjtore/ECIT}
}
```
