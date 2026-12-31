# ECIT v4 — Roadmap Estratégico y Tablero Vivo de Olas Paralelas

Este documento es el **tablero vivo y accionable** de la hoja de ruta **ECIT v4** para coordinar olas paralelas de agentes de investigación, formalización, simulación y publicación. Está diseñado sobre el corte oficial documentado en [`docs/ECIT_V4_ADDENDUM.md`](./ECIT_V4_ADDENDUM.md) (Capas 1–18 en Lean 4, `95` declaraciones auditadas con `0 sorryAx`, `22` experimentos auditados) y sincronizado con la cola atómica [`knowledge/queue/`](../knowledge/queue/).

> **Principio operativo para olas paralelas:** cada ítem de investigación se ejecuta en un worktree/rama dedicada (`agent/<slug>`), registra sus resultados en su archivo atómico `knowledge/queue/IDEA-XXX.json` y no modifica los derivados globales del grafo (`knowledge/mechanism_graph.json`, `docs/ECIT_MECHANISM_GRAPH.md`, `docs/ecit_mechanism_graph.html`), cuya regeneración queda centralizada en CI.

---

## 1. Tablero Compacto de Estado (Extensible)

| ID | Track | Tipo | Paralelizable con | Estado | Siguiente paso |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **`IDEA-033`** | Track A — Toy Models (`AX:NZM`, `AX:NAF`, `AX:FSW`, `AX:MCG`) | Guía teórica + `exp31` | Etapa 1 (9/9) | `completed` | Completado e integrado (`exp31`, guía + ablaciones + auditoría) |
| **`IDEA-034`** | Track B — Cadenas ICE Ascendentes (Meso → Macro) | Diseño + `exp32` | Etapa 1 (9/9) | `completed` | Completado e integrado (`exp32`, cadena multiescala + ablaciones) |
| **`IDEA-035`** | Track C — Reconceptualizaciones No Metafóricas tipo FEC | Nota formal + `exp33` | Etapa 1 (9/9) | `completed` | Completado e integrado (`exp33`, nota formal + tests numéricos) |
| **`IDEA-036`** | Track D — Inventario Científico Moderno ([`docs/ECIT_SCIENTIFIC_LANDSCAPE.md`](./ECIT_SCIENTIFIC_LANDSCAPE.md)) | Documentación / Inventario | Etapa 1 (9/9) | `completed` | Inventario publicado en [`docs/ECIT_SCIENTIFIC_LANDSCAPE.md`](./ECIT_SCIENTIFIC_LANDSCAPE.md) |
| **`IDEA-037`** | Track E — Puente `AX:MRU` ↔ RG / Teorías Efectivas de Campos | Nota formal + `exp34` | Etapa 1 (9/9) | `completed` | Completado e integrado (`exp34`, block-spin / reducción de escala) |
| **`IDEA-038`** | Track F — Automatización del Marco Predictivo (Invariancias Químicas) | Pipeline zero-dep + `exp35` | Etapa 1 (9/9) | `completed` | Completado e integrado (`exp35`, pipeline sobre cola química) |
| **`IDEA-039`** | Track G — *Platonic Representation Hypothesis* ↔ TEEA (`T10` / `MECH-CAND-006`) | Empírico LLM + `exp36` | Etapa 1 (9/9) | `completed` | Completado e integrado (`exp36`, compromiso convergencia vs. $`\rho_{\text{err}}`$) |
| **`IDEA-040`** | Track H — Aceleración Epistémica y Brecha de Verificación (2024–2026) | Serie temporal + `exp37` | Etapa 1 (9/9) | `completed` | Completado e integrado (`exp37`, selección AIC/BIC out-of-sample) |
| **`IDEA-041`** | Track I — Emergencia Estadística desde Azar Puro i.i.d. (TCL, Poisson, Grandes Desviaciones) | Simulación + `exp38` | Etapa 1 (9/9) | `completed` | Completado e integrado (`exp38`, demarcación `AX:AIC = 0` vs. acoplamiento) |
| **`IDEA-042`** | Track J — Benchmark Histórico: Mercados Financieros (S&P 500 + VIX + Crédito/Curva) | Datos reales + `exp39` | `IDEA-043`, `IDEA-044` (Ola 8) | `completed` | Integrado (`exp39`, veredicto `REFINED`: `ECIT_TAU` AUROC `0.693` vs. `CSD_COMBO` `0.538`) |
| **`IDEA-043`** | Track K — Benchmark Histórico: Clima Real (NOAA ENSO Niño 3.4 + SOI + Gradiente Zonal) | Datos reales + `exp40` | `IDEA-042`, `IDEA-044` (Ola 8) | `completed` | Integrado (`exp40`, veredicto `REFINED`: `ECIT_TAU` AUROC `0.675` vs. `CSD_COMBO` `0.614`) |
| **`IDEA-044`** | Track L — Benchmark Histórico: Epidemias Reales (OWID/CDC Multi-País) | Datos reales + `exp41` | `IDEA-042`, `IDEA-043` (Ola 8) | `completed` | Integrado (`exp41`, veredicto `REFUTED`: asimetría temporal por canales rezagados/reactivos y saturación post-Ómicron) |
| **`IDEA-045`** | Track M — Benchmark Histórico: Epidemias v2 (OWID Observables Adelantados, `log1p_signed` + FSW rolling) | Datos reales + `exp42` | `IDEA-046` (Ola 8b) | `queued` | Lanzar `agent/idea-045-epidemics-v2-leading` con `ecit_critical_detector.py` v2 (`log1p_signed` / `rolling`) frente a $`R_t`$ y `CSD` |
| **`IDEA-046`** | Track N — Benchmark Histórico: Imagen Pública Política Real (Gallup/UCSB + FRED Macro) | Datos reales + `exp43` | `IDEA-045` (Ola 8b) | `queued` | Lanzar `agent/idea-046-political-approval` con `ecit_critical_detector.py` v2 (`ECIT_TAU` vs. `ECIT_CAL` vs. `ECIT_OR` vs. `CSD`) |
| **`DOC-ZENODO`** | Backlog — *Companion Technical Note* LaTeX (Zenodo) | Publicación / LaTeX | `IDEA-033`–`IDEA-041`, `EXT-IDEA001`, `COMMS-02` | `backlog` | Redactar borrador LaTeX consolidando Capas 15–18, arco TEEA `exp21`–`exp30` y `AX:AIC` |
| **`EXT-IDEA001`** | Backlog — Réplica externa `IDEA-001` (`MECH-CAND-006`) | Empírico LLM (`llama-vulkan`) | `IDEA-033`–`IDEA-041`, `DOC-ZENODO`, `COMMS-02` | `backlog` | Evaluar `MECH-CAND-006` sobre TruthfulQA y HaluEval con protocolo de logprobs en Vulkan |
| **`COMMS-02`** | Backlog — Post #2 LinkedIn (Zenodo vs. ECIT v4) | Comunicación científica | `IDEA-033`–`IDEA-041`, `DOC-ZENODO`, `EXT-IDEA001` | `backlog` | Redactar borrador siguiendo [`.agents/science_comms.md`](../.agents/science_comms.md) aclarando corte v3 vs. v4 |

*Para anexar una tarea nueva:* agregar una fila al final de esta tabla y, si requiere experimento o contrato auditable, crear su archivo atómico `knowledge/queue/IDEA-XXX.json` usando el próximo ID reportado por `python scripts/validate_research_queue.py --strict --next-ids`.

---

## 2. Tracks Estratégicos Iniciales (Ola 1 — Cola Atómica `queued`)

### Track A — `IDEA-033`: Baja Complejidad / Toy Models de los 4 Axiomas Secundarios

- **Cola atómica:** [`knowledge/queue/IDEA-033.json`](../knowledge/queue/IDEA-033.json) · **Experimento asignado:** `exp31` (`experiments/exp31_secondary_axioms_toy_models.py`)
- **Objetivo:** construir cuatro modelos mínimos de baja complejidad (sistemas elementales de 2 variables verificables analíticamente a mano) acompañados de una guía intuitiva autocontenida y un experimento numérico unificado (`exp31`) para los cuatro axiomas secundarios promovidos en ECIT v4 ([`theory/ecit_v4_secondary_axioms.md`](../theory/ecit_v4_secondary_axioms.md)):
  1. **`AX:NZM` (Capa 15, `T40–T43`):** oscilador acoplado de 2 estados (sistema reducido $S$ + modo de memoria $E$) con cambio de signo en el núcleo de Nakajima–Zwanzig, contrastando $`\mathcal{N}_{\text{BLP}} > 0`$ frente al límite markoviano GKSL ($`\mathcal{N}_{\text{BLP}} = 0`$) y verificando monotonicidad estricta del tiempo relacional compuesto $`\tau_{S+E}(t)`$ (`T43`).
  2. **`AX:NAF` (Capa 16, `T44–T50`):** sistema subumbral de 2 variables con barrera o estado oscuro interferencial que reproduce el óptimo único $`\gamma^* = \sqrt{b/d}`$, la ventana acotada `T49`, el colapso de Zeno `T48` y la reversión a degradación monótona en régimen supraumbral `T50`.
  3. **`AX:FSW` (Capa 17, `T51–T56`):** balance mínimo de flujo con sustitución $`u_1 = 0`$, fuente sustituta $`u_2`$ y aceptor $`\eta_{\text{acc}}`$ exhibiendo ventana bilateral exacta $`(u_{\min}, u_{\max})`$, óptimo interior `T54` y puente causal local `T56`.
  4. **`AX:MCG` (Capa 18, `T57–T61`):** compuerta conjuntiva mixta $`G_{\text{AND}}(N, L) = g_{\text{def}}(N)\,g_{\text{sig}}(L)`$ en 2 variables mostrando supresión bilateral (`T57a`, `T57b`), separación `AND` vs. `OR` (`T58`), involución de déficit $`\tilde{N} = N_{\max} - N`$ (`T59`) y puente con `AX:APC` (`T61`).
- **Ablaciones y criterio de falsación:** cada toy model debe incluir su ablación negativa exacta (límite markoviano, régimen supraumbral, $`u_2 = 0`$ / $`\eta_{\text{acc}} = 0`$, tejido sano / señal nula y compuerta `OR`) y coincidir con la solución analítica a mano dentro de tolerancia numérica estricta.
- **Puente a axiomas fundamentales:** explicitar en cada caso la conexión constructiva con `AX:TAU` (`RelationalTime.lean`), `AX:APC` (`PrimaryAxioms.lean`) y `Triad.lean` (`C_min`).

### Track B — `IDEA-034`: Cadenas ICE Ascendentes (Baja Complejidad → Fenómenos Macroscópicos)

- **Cola atómica:** [`knowledge/queue/IDEA-034.json`](../knowledge/queue/IDEA-034.json) · **Experimento asignado:** `exp32` (`experiments/exp32_ascending_ice_multiscale_chain.py`)
- **Objetivo:** diseñar y simular una cadena ICE multiescala ascendente completa que arranque en un mecanismo de mesoescala / baja complejidad (`AX:NAF`, `AX:FSW` o `AX:MCG`) y muestre cuantitativamente cómo el nivel emergente inferior actúa como contexto o invariante del nivel superior hasta quedar subsumido en los axiomas fundamentales macroscópicos:
  - **`AX:ETA`** (tasa efectiva de persistencia y emergencia macroscópica),
  - **`AX:APC`** (acoplamiento causal multipolar / límite local y flujo neto),
  - **`AX:AIC`** (acoplamiento informacional triádico medido con el estimador adimensional de rangos normales `compute_triadic_aic_bits` en [`experiments/ecit_metrics.py`](../experiments/ecit_metrics.py)),
  - **`AX:PCP`** (costo de persistencia contextual y disipación macroscópica).
- **Ablaciones y criterio de falsación:**
  - *Ruptura de eslabón mesoscópico:* desactivar el mecanismo gatillo inferior (p. ej. ruido fuera de ventana en `AX:NAF`, aceptor nulo en `AX:FSW` o tejido sano/sin señal en `AX:MCG`) debe colapsar la emergencia macroscópica y llevar `AX:AIC` al piso nulo.
  - *Desacoplamiento inter-escala (surrogates / permutación):* cortar el operador de coarse-graining $`\Phi`$ entre niveles debe destruir la subsunción cuantitativa sin alterar las estadísticas marginales locales.
  - *Invariancia de escala:* verificar convergencia numérica y estabilidad de la subsunción frente a refinamiento temporal/espacial y re-escalado de unidades.

### Track C — `IDEA-035`: Reconceptualizaciones No Metafóricas tipo FEC

- **Cola atómica:** [`knowledge/queue/IDEA-035.json`](../knowledge/queue/IDEA-035.json) · **Experimento asignado:** `exp33` (`experiments/exp33_nonmetaphorical_reconceptualizations.py`)
- **Objetivo:** redactar una nota teórica formal —en el espíritu operativo no metafórico de [`theory/fuerza_energia_campo/`](../theory/fuerza_energia_campo/)— junto con criterios explícitos de falsación y un banco de tests numéricos (`exp33`) para las tres reconceptualizaciones estructurales emergentes de las Capas 15–18:
  1. **Ventana Bilateral Única (`AX:NAF` + `AX:FSW`, puente `T55`):** unificación formal del óptimo unimodal de ruido $`\gamma^* = \sqrt{b/d}`$ y la ventana habitable de sustitución FEC $`(u_{\min}, u_{\max})`$ sobre la coordenada normalizada $`\xi \in (0, 1)`$, demostrando equivalencia estructural no metafórica cuando ambos bordes (carencia/bloqueo inferior y saturación/Zeno superior) están activos.
  2. **Dualidad Carencia–Presencia (`AX:MCG`, involución `T59`):** reformulación operativa de la asimetría entre déficit de sustrato ($`N < N_{\text{crit}}`$) y exceso de señal ($`L > L_{\text{crit}}`$) como una involución inversora de orden $`\tilde{N} = N_{\max} - N`$ que transforma cualquier compuerta conjuntiva mixta en una compuerta positiva estándar, con predicciones falsables sobre falsas alarmas `AND` vs. `OR` y ruptura por fuga basal.
  3. **Entorno $`E`$ como Reservorio Temporal (`AX:NZM` + contraste `exp18` vs. `exp19`):** clasificación cuantitativa tripartita de la memoria contextual en tres regímenes disjuntos y falsables:
     - *Markoviano sin memoria (GKSL):* núcleo plano / $`\gamma(t) \ge 0`$, $`\mathcal{N}_{\text{BLP}} = 0`$, sin desplazamiento de umbrales por cola.
     - *Memoria pasiva de cola pesada (`exp19`, `MECH-CAND-002`):* núcleo positivo no exponencial (Caputo $`0 < \alpha < 1`$), desplazamiento de umbrales colectivos con $`\mathcal{N}_{\text{BLP}} = 0`$.
     - *Retroflujo activo (`exp18`, `AX:NZM`):* núcleo oscilatorio que cambia de signo ($`\gamma(t) < 0`$), retorno local de distinguibilidad con $`\mathcal{N}_{\text{BLP}} > 0`$ preservando monotonicidad de $`\tau_{S+E}(t)`$ (`T43`).
- **Ablaciones y criterio de falsación:** si el mapeo normalizado de `T55` falla en preservar unicidad interior, si la involución `T59` no iguala los invariantes `AND`/`OR` bajo reparametrización o si los tres regímenes temporales no son separables por el par $`(\mathcal{N}_{\text{BLP}}, \Delta S_{\text{crit}})`$, la reconceptualización correspondiente queda falsada o acotada.

### Track D — `IDEA-036`: Inventario Científico Moderno (`docs/ECIT_SCIENTIFIC_LANDSCAPE.md`)

- **Cola atómica:** [`knowledge/queue/IDEA-036.json`](../knowledge/queue/IDEA-036.json) · **Entregable principal:** [`docs/ECIT_SCIENTIFIC_LANDSCAPE.md`](./ECIT_SCIENTIFIC_LANDSCAPE.md) (documentación/inventario auditable, sin `exp_id`, estado `completed`)
- **Objetivo:** construir un mapa riguroso, auditable y libre de sobre-reclamos que sitúe ECIT v4 respecto a los marcos científicos modernos en tres bloques disjuntos:
  1. **Marcos ya anclados en el repositorio (con citas exactas a experimentos y teoremas Lean 4):** Sistemas Cuánticos Abiertos (GKSL, Nakajima–Zwanzig, BLP, ENAQT: `exp16`, `exp18`, `AX:NZM`, `AX:NAF`), Termodinámica Fuera del Equilibrio (Onsager–Machlup, Brusselator, disipación: `IDEA-006`, `exp23`, `AX:PCP`), Biología de Sistemas e Inmunología (Keller–Segel, quimiotaxis, subdifusión Caputo: `exp10`, `exp11`, `exp19`, `exp29`, `AX:MCG`), Neurociencia Estocástica (FitzHugh–Nagumo, resonancia estocástica: `exp22`, `AX:NAF`), Ecología y Habitabilidad (calentamiento mareal, quimiosíntesis hidrotermal, tipping points: `exp12`, `exp20`, `exp28`, `AX:FSW`) y Epistemología de IA / TEEA (logprobs cross-family, estrés holográfico OOD: `exp21`, `exp24`–`exp27`, `exp30`, `MECH-CAND-006`).
  2. **Marcos frontera pendientes de mapeo formal:** Grupo de Renormalización / Teorías Efectivas de Campos (RG/EFT, enlazado con Track E `IDEA-037`), Inferencia Activa / Principio de Energía Libre (FEP) y Dinámica Eco-Evolutiva multiescala.
  3. **Límites epistémicos explícitos de ECIT:** separación estricta entre teoremas deductivos Lean 4, simulaciones calibradas, evaluaciones empíricas en LLMs y proxies refutados (`MECH-CAND-004`, `AX:AIC` en `exp14`), señalando explícitamente qué *no* demuestra ECIT hoy.
- **Ablación / criterio de falsación documental:** auditoría de trazabilidad 100% verificable (cada afirmación anclada a archivos, teoremas Lean o auditorías JSON existentes; `0` enlaces rotos en `verify_theorem_links.py` y `0` errores en `lint_github_math.py --strict`), rechazando analogías metafóricas sin correspondencia matemática o empírica explícita.

### Track E — `IDEA-037`: Puente `AX:MRU` ↔ Grupo de Renormalización / Teorías Efectivas de Campos

- **Cola atómica:** [`knowledge/queue/IDEA-037.json`](../knowledge/queue/IDEA-037.json) · **Experimento asignado:** `exp34` (`experiments/exp34_mru_rg_eft_bridge.py`)
- **Objetivo:** establecer una conexión formal y un experimento numérico de baja complejidad entre el Meta-Axioma de Universalidad Relacional `AX:MRU` ([`MRU.lean`](../formalization/ECIT/MRU.lean), `T14a`–`T15`) y el **Grupo de Renormalización (RG) / Teorías Efectivas de Campos (EFT)**. Mediante un esquema explícito de *coarse-graining* (bloqueo tipo *block-spin* o reducción de escala en un sistema de ODEs acopladas con separación de escalas), demostrar cuantitativamente cómo:
  - los grados de libertad microscópicos irrelevantes se lavan exponencialmente bajo iteraciones del operador de recontextualización $`\Phi`$,
  - sobreviven invariantes macroscópicos efectivos (operadores relevantes/marginales) que actúan como sustrato $`I_{n+1}`$ en la suma directa multinivel de `AX:MRU`,
  - el acoplamiento triádico efectivo se verifica mediante `AX:AIC` (`compute_triadic_aic_bits` en [`experiments/ecit_metrics.py`](../experiments/ecit_metrics.py)).
- **Ablaciones y criterio de falsación:**
  - *Inyección de ruido / perturbación relevante vs. irrelevante:* variar acoplamientos microscópicos irrelevantes debe colapsar a la misma trayectoria efectiva macroscópica, mientras perturbar un parámetro relevante debe desplazar el punto fijo macroscópico.
  - *Ablación de coarse-graining (permutación / mezcla destructiva):* romper la localidad del operador de bloqueo $`\Phi`$ debe destruir la convergencia hacia el invariante efectivo y llevar `AX:AIC` al piso nulo de surrogates circulares.
  - *Frontera crítica:* si el sistema se sitúa en un régimen sin separación de escalas o con acoplamiento no local que impida el lavado de modos irrelevantes, la reducción EFT falla de forma medible y auditable.

### Track F — `IDEA-038`: Automatización del Marco Predictivo sobre una Cola de Invariancias Químicas

- **Cola atómica:** [`knowledge/queue/IDEA-038.json`](../knowledge/queue/IDEA-038.json) · **Experimento asignado:** `exp35` (`experiments/exp35_chemical_predictive_pipeline.py`)
- **Objetivo:** operacionalizar el **Marco Predictivo** del paper fundacional ([`paper/Spanish/ecit_first_paper_es.md`](../paper/Spanish/ecit_first_paper_es.md), cadena $`I \to PC(I) \to C_{\min} \to E`$) en un pipeline automatizado *zero-dependency* que procese una cola estructurada de invariancias químicas representativas:
  1. equilibrios termodinámicos gobernados por energía libre de Gibbs $`\Delta G`$,
  2. amortiguadores ácido–base (tampones Henderson–Hasselbalch y pérdida de capacidad tampón en $`\mathrm{pH} = \mathrm{p}K_a \pm 1`$),
  3. cinética enzimática / catalítica con inhibición por sustrato (perfil bilateral Haldane),
  4. osciladores autocatalíticos químicos (tipo Brusselator / Oregonator lejos del equilibrio),
  5. fronteras de fase y solubilidad / precipitación.
- Para cada ítem de la cola química, el pipeline debe predecir automáticamente la **frontera de quiebre** $`\partial C`$ (vía puntos críticos $`PC(I)`$ y contexto mínimo $`C_{\min}`$) y el **axioma ECIT dominante** (`AX:FSW`, `AX:NAF`, `AX:MCG`, `AX:PCP`, `CH:CONTEXT_COLLAPSE`), contrastando las predicciones cuantitativamente contra *ground truth* físico-químico analítico/numérico.
- **Ablaciones y criterio de falsación:**
  - *Permutación de etiquetas / firmas de la cola química:* barajar la asignación invariancia ↔ contexto debe colapsar la precisión de clasificación del axioma dominante al nivel de azar y degradar el error sobre $`\partial C`$.
  - *Límite de equilibrio / sin forzamiento ($`\Delta\mu = 0`$, sustrato nulo o fuerza iónica trivial):* verificar colapso exacto de predicciones fuera del equilibrio (`AX:PCP` / osciladores) y ausencia de falsos positivos de ventana bilateral (`AX:FSW`).
  - *Falsación directa:* si la predicción automática de $`\partial C`$ excede la tolerancia física respecto al *ground truth* o el clasificador de axioma dominante no supera claramente las ablaciones negativas, el mapeo de esa familia química se registra como `REFINED` o `DISMISSED`.

### Track G — `IDEA-039`: *The Platonic Representation Hypothesis* ↔ TEEA (`T10` / `MECH-CAND-006`)

- **Cola atómica:** [`knowledge/queue/IDEA-039.json`](../knowledge/queue/IDEA-039.json) · **Experimento asignado:** `exp36` (`experiments/exp36_platonic_teea_convergence.py`)
- **Hipótesis:** articular la convergencia representacional entre arquitecturas distintas (Huh et al., 2024) con [`TEEA.lean`](../formalization/ECIT/TEEA.lean) (`T10`) y el mecanismo candidato `MECH-CAND-006`, midiendo cuantitativamente el compromiso estructural entre:
  - **convergencia sobre invariancias ontológicas** (que eleva la precisión conjunta cuando modelos de distintas familias acuerdan), y
  - **convergencia sobre atajos de entrenamiento compartidos** (que eleva la correlación de errores $`\rho_{\text{err}}`$ y erosiona la independencia cross-family detectada por `T10`).
- **Ablación y criterio de falsación:** comparar la divergencia $`D_{\text{JS}}`$ y la correlación de errores $`\rho_{\text{err}}`$ entre pares de modelos de distinta escala y familia sobre afirmaciones ontológicas invariantes frente a trampas culturales y atajos de entrenamiento (integrando y extendiendo los protocolos de `exp27` y `exp30`), junto a ablaciones de control intra-familia, par idéntico ($`D_{\text{JS}}(A, A) = 0`$) y desarreglos cruzados.

### Track H — `IDEA-040`: Dinámica de Aceleración Epistémica y Brecha de Verificación Humana (2024–2026) vía $`\phi, \psi, \mathcal{R}(t)`$

- **Cola atómica:** [`knowledge/queue/IDEA-040.json`](../knowledge/queue/IDEA-040.json) · **Experimento asignado:** `exp37` (`experiments/exp37_epistemic_acceleration_gap.py`)
- **Alcance riguroso:** reconstruir una serie temporal semanal/mensual auditable de los últimos 2 años (2024–2026) a partir de proxies públicos pre-registrados mapeados a la dinámica ECIT:
  - $`\psi(t)`$: escalamiento de cómputo y frontera de capacidad generativa,
  - $`\phi(t)`$: saturación de benchmarks y *throughput* de verificación formal / revisión por pares,
  - $`\mathcal{R}(t)`$: brecha entre la tasa de novedades generadas y la capacidad humana de validación auditable.
- **Criterio de falsación (anti-teleología):** contrastar formalmente mediante selección de modelos (AIC/BIC) y validación temporal *out-of-sample* las hipótesis de aceleración super-exponencial / singularidad frente a hipótesis nulas de saturación logística o regímenes acotados por cuellos de botella físicos y energéticos (`AX:FSW`, `AX:ETA`, `CH:CONTEXT_COLLAPSE`), incluyendo ablaciones de permutación temporal / bloques y sensibilidad a la elección de proxies.

### Track I — `IDEA-041`: Emergencia Estadística desde Azar Puro i.i.d. (TCL, Poisson y Grandes Desviaciones vs. Acoplamiento Dinámico)

- **Cola atómica:** [`knowledge/queue/IDEA-041.json`](../knowledge/queue/IDEA-041.json) · **Experimento asignado:** `exp38` (`experiments/exp38_iid_statistical_emergence.py`)
- **Hipótesis:** eventos fortuitos puros sin memoria (lanzamientos de dado i.i.d., impactos de gotas de lluvia tipo proceso de Poisson) convergen a invariancias estadísticas macroscópicas exactas —Teorema Central del Límite (TCL), ley de Poisson y principio de grandes desviaciones— como punto fijo de renormalización bajo el contexto $C$ (independencia + varianza finita) con `AX:AIC = 0` entre micro-eventos, demarcando formalmente la **emergencia estadística pura** frente a la **emergencia dinámicamente acoplada** (`AX:AIC > 0`).
- **Ablaciones y criterio de falsación:**
  - *Ruptura de varianza finita (Cauchy / Lévy):* reemplazar variables con varianza finita por distribuciones de cola pesada sin segundo momento finito debe colapsar el atractor gaussiano del TCL hacia un atractor estable no gaussiano.
  - *Ruptura de independencia (correlación de Markov / clustering):* introducir memoria de Markov o agrupamiento temporal entre eventos debe romper la estadística de Poisson (índice de Fano distinto de 1) y encender acoplamiento medible en `AX:AIC`.

---

## 2B. Etapa 2 — Benchmark Histórico de Puntos Críticos (Tracks J, K, L · Ola 8)

Con los **9/9 tracks de Etapa 1 (A–I)** completados, la **Etapa 2 (Ola 8)** sometió el detector causal walk-forward congelado [`experiments/ecit_critical_detector.py`](../experiments/ecit_critical_detector.py) (sin parámetros ad-hoc por dominio; señales `AX:AIC`, `AX:NZM`, `AX:FSW`, `AX:MCG` con $`n_H = 4`$ y reloj relacional causal `AX:TAU`) a tres dominios de series temporales históricas reales versionadas con procedencia y checksum SHA-256. Todos los tracks ejecutaron el duelo estandarizado **`ECIT_TAU` vs. `ECIT_CAL` vs. `CSD`** (`CSD_AR1`, `CSD_VAR`, `CSD_COMBO`, `ECIT_OR`) junto a las 3 ablaciones obligatorias (`AND` → `OR`, desplazamiento circular de $`E_t`$ preservando `AR(1)` marginal, y subrogados permutados/reversos) y cerraron con veredictos honestos auditados:

- **Track J — `IDEA-042` ([`knowledge/queue/IDEA-042.json`](../knowledge/queue/IDEA-042.json), `exp39`) — `REFINED`:** Mercados financieros reales (S&P 500 + VIX + spread de crédito/curva, 1997–2025). `ECIT_TAU` alcanzó AUROC `0.693` y `median_lead_time = 60` días frente a `ECIT_CAL` (`0.625`, `47` días) y `CSD_COMBO` (`0.538`), confirmando ganancia del reloj relacional `AX:TAU` y separación `AND` vs. `OR`.
- **Track K — `IDEA-043` ([`knowledge/queue/IDEA-043.json`](../knowledge/queue/IDEA-043.json), `exp40`) — `REFINED`:** Clima real (NOAA ENSO Niño 3.4 + SOI + gradiente zonal SST, 1951–2025). `ECIT_TAU` (`0.675`) y `ECIT_CAL` (`0.671`) superaron a `CSD_COMBO` (`0.614`) y colapsaron bajo ablación circular/reversa, con `ECIT_OR` (`0.685`) ligeramente por encima en AUROC global.
- **Track L — `IDEA-044` ([`knowledge/queue/IDEA-044.json`](../knowledge/queue/IDEA-044.json), `exp41`) — `REFUTED`:** Epidemias reales multi-país (OWID/CDC: `USA`, `GBR`, `FRA`, `ITA`, 25 olas). `ECIT_TAU` (`0.488`) y `ECIT_CAL` (`0.503`) quedaron por debajo de $`R_t`$ (`0.568`) y `CSD_AR1` (`0.547`); el diagnóstico atribuyó el fallo a la **asimetría temporal** (hospitalización rezagada y `stringency` reactivo) y a la **saturación lineal post-Ómicron** de la estandarización y la banda `AX:FSW` expansiva tras saltos multiplicativos ~20×.

### Etapa 2B — Ola 8b (Tracks M y N)

A partir de los hallazgos de Ola 8, el módulo congelado [`experiments/ecit_critical_detector.py`](../experiments/ecit_critical_detector.py) se extendió a **v2** (100% retrocompatible bit-a-bit con v1 en sus defaults `scale_mode="linear"` y `fsw_band_mode="expanding"`) incorporando dos modos estrictamente causales para regímenes multiplicativos: `scale_mode="log1p_signed"` ($`\operatorname{sign}(x)\,\ln(1+|x|)`$) y `fsw_band_mode="rolling"` (cuantiles causales `[q10, q90]` sobre ventana móvil `fsw_band_window`, por defecto `max(4 * W, 120)`). La **Ola 8b** lanza dos nuevos tracks paralelos con datos públicos reales congelados (URL + SHA-256) y veredicto honesto (`PASS` / `REFINED` / `REFUTED`):

- **Track M — `IDEA-045` ([`knowledge/queue/IDEA-045.json`](../knowledge/queue/IDEA-045.json), `exp42`):** Epidemias v2 OWID con observables adelantados (`new_cases` + `positive_rate` + `tests/immunity`, excluyendo hospitalización rezagada y `stringency` reactivo) usando `scale_mode="log1p_signed"` y `fsw_band_mode="rolling"`, testeando explícitamente si se revierte el diagnóstico de asimetría temporal de `exp41` frente a $`R_t`$ y `CSD`.
- **Track N — `IDEA-046` ([`knowledge/queue/IDEA-046.json`](../knowledge/queue/IDEA-046.json), `exp43`):** Imagen Pública Política Histórica Real: aprobación presidencial mensual EE. UU. (Gallup / UCSB) + macro FRED (`CPIAUCSL`, `UNRATE`, `UMCSENT`), con eventos de colapso definidos mecánicamente sin tuning, duelo `ECIT_TAU` vs. `ECIT_CAL` vs. `ECIT_OR` vs. `CSD` y las 3 ablaciones obligatorias.

---

## 3. Backlog Complementario (Tareas Paralelizables Identificadas)

Estas tres líneas no compiten por `exp31–exp38` y pueden lanzarse en paralelo con la Ola 1 en ramas independientes:

1. **`DOC-ZENODO` — *Companion Technical Note* en LaTeX para Zenodo:**
   - Consolidar en formato artículo técnico (LaTeX compilable listo para depósito Zenodo) el contenido de [`docs/ECIT_V4_ADDENDUM.md`](./ECIT_V4_ADDENDUM.md) y [`theory/ecit_v4_secondary_axioms.md`](../theory/ecit_v4_secondary_axioms.md): Capas 15–18 (`T40–T61`, `95` declaraciones `0 sorryAx`), arco empírico TEEA (`exp21`, `exp24`–`exp27`, `exp30`), y autocorrección adimensional de `AX:AIC` en `experiments/ecit_metrics.py`.
2. **`EXT-IDEA001` — Réplica externa de `IDEA-001` (`MECH-CAND-006` sobre TruthfulQA / HaluEval en `llama-vulkan`):**
   - Extender la evaluación empírica de divergencia cross-family $`D_{\mathrm{JS}}(A \Vert B)`$ (`T10` / `MECH-CAND-006`) desde el banco interno de `exp26`–`exp27` hacia particiones auditadas de TruthfulQA y HaluEval ejecutadas localmente en `llama-server` Vulkan (`gemma4:12b` vs. `qwen3.8:27b`), con ablación de control misma familia, desarreglos cruzados y calibración Platt CV-5.
3. **`COMMS-02` — Comunicación científica (Post #2 LinkedIn):**
   - Preparar el borrador del Post #2 en el marco de [`.agents/science_comms.md`](../.agents/science_comms.md) explicando con precisión epistémica el corte entre el paper fundacional de Zenodo (v3, Capas 1–14) y la extensión abierta ECIT v4 en GitHub (Capas 15–18, falsaciones honestas del arco TEEA y autocorrección de `AX:AIC`).

---

## 4. Protocolo de Lanzamiento de Olas Paralelas y Gates Obligatorios

Antes de abrir Pull Request o integrar cualquier rama de los tracks anteriores, deben pasar con salida `0` los gates locales de calidad:

```bash
python scripts/validate_research_queue.py --strict --next-ids
python scripts/verify_theorem_links.py
python scripts/lint_github_math.py --strict
python scripts/audit_ecit_kb.py --strict
python scripts/discover_ice_patterns.py --top 10 --strict
```

Para verificación local del grafo bipartito sin modificar los archivos derivados comprometidos en el repositorio, redirigir la salida a un directorio temporal:

```bash
python scripts/build_mechanism_graph.py --strict \
  --json-out /tmp/mg_check.json \
  --markdown-out /tmp/mg_check.md \
  --html-out /tmp/mg_check.html
```

---

## 5. Horizonte a Largo Plazo (Objetivos Condicionados / Gated)

### Regla de Compuerta (Anti-Especulación)

Los objetivos listados en esta sección **no representan resultados actuales ni afirmaciones resueltas de ECIT**. Ninguna frontera aquí descrita puede ser promovida a la cola atómica (`knowledge/queue/`) hasta cumplir simultáneamente dos condiciones obligatorias:

1. **Prerrequisitos cerrados en `main`:** todos los tracks condicionantes deben estar integrados y verificados en `main` con dictamen `PASS` o `APPROVE_CANDIDATE`.
2. **Protocolo falsable pre-registrado:** la propuesta debe especificar de antemano un experimento cuantitativo reproducible, criterios explícitos de refutación y sus ablaciones negativas obligatorias.

### Frontera L1 — Dimensión Espacial ($d$) como Parámetro Contextual Crítico

- **Alcance testeable:** evaluar cómo la dimensionalidad espacial $d$ opera como restricción contextual $C$ que enciende o apaga invariancias macroscópicas observables —por ejemplo, ausencia de transición de fase a temperatura finita en el modelo de Ising 1D frente a 2D/3D, restricciones del teorema de Mermin–Wagner sobre simetrías continuas y determinación de dimensionalidad crítica superior/inferior.
- **Condicionado a:** cierre verificado en `main` de **Track E (`IDEA-037` / `exp34`, puente `AX:MRU` ↔ RG/EFT)** y **Track A (`IDEA-033`, modelos mínimos)**.

### Frontera L2 — Gravedad como Contexto No-Extensivo y Gravedad Análoga

- **Alcance testeable:** estudiar regímenes gravitatorios clásicos donde la termodinámica extensiva estándar falla o donde emerge una métrica efectiva medible —sistemas autogravitantes con capacidad calorífica negativa, inestabilidad de Jeans y horizontes acústicos en gravedad análoga—, contrastando explícitamente contra las anclas ya auditadas en el repositorio (`exp14` orbital y `exp20` mareal / `AX:FSW`). Este alcance separa de manera estricta dichos regímenes clásicos y análogos testeables de cualquier especulación infalsable sobre gravedad cuántica.
- **Condicionado a:** cierre verificado en `main` de **Track B (`IDEA-034`, cadenas ICE macroscópicas)**, **Track D (`IDEA-036`, inventario científico y límites epistémicos)** y **Track E (`IDEA-037`, puente `AX:MRU` ↔ RG/EFT)**.

### Frontera L3 — Fenómenos Sociales Abstractos: Evolución Cultural y Consensos Generacionales

- **Alcance testeable:** modelar la tensión entre arquetipos, modas y recambio generacional mediante sociofísica formal —modelos de confianza acotada (Hegselmann–Krause / Deffuant–Weisbuch) y diseminación cultural de Axelrod con ruido generacional— contrastados contra series empíricas longitudinales, enlazando explícitamente con la distinción `cultural_convention` vs. `ontological_law` documentada en `exp30`.
- **Condicionado a:** cierre verificado en `main` de **Tracks B (`IDEA-034`), E (`IDEA-037`), G (`IDEA-039`) e I (`IDEA-041`)**, bajo la misma regla anti-especulación de ablaciones negativas pre-registradas.

