# ECIT v4 — Roadmap Estratégico y Tablero Vivo de Olas Paralelas

Este documento es el **tablero vivo y accionable** de la hoja de ruta **ECIT v4** para coordinar olas paralelas de agentes de investigación, formalización, simulación y publicación. Está diseñado sobre el corte oficial documentado en [`docs/ECIT_V4_ADDENDUM.md`](./ECIT_V4_ADDENDUM.md) (Capas 1–18 en Lean 4, `95` declaraciones auditadas con `0 sorryAx`, `22` experimentos auditados) y sincronizado con la cola atómica [`knowledge/queue/`](../knowledge/queue/).

> **Principio operativo para olas paralelas:** cada ítem de investigación se ejecuta en un worktree/rama dedicada (`agent/<slug>`), registra sus resultados en su archivo atómico `knowledge/queue/IDEA-XXX.json` y no modifica los derivados globales del grafo (`knowledge/mechanism_graph.json`, `docs/ECIT_MECHANISM_GRAPH.md`, `docs/ecit_mechanism_graph.html`), cuya regeneración queda centralizada en CI.

---

## 1. Tablero Compacto de Estado (Extensible)

| ID | Track | Tipo | Paralelizable con | Estado | Siguiente paso |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **`IDEA-033`** | Track A — Toy Models (`AX:NZM`, `AX:NAF`, `AX:FSW`, `AX:MCG`) | Guía teórica + `exp31` | `IDEA-034`, `IDEA-035`, `DOC-ZENODO`, `EXT-IDEA001`, `COMMS-02` | `queued` | Lanzar rama `agent/idea-033-secondary-axioms-toy-models` y construir `exp31` + guía intuitiva |
| **`IDEA-034`** | Track B — Cadenas ICE Ascendentes (Meso → Macro) | Diseño + `exp32` | `IDEA-033`, `IDEA-035`, `DOC-ZENODO`, `EXT-IDEA001`, `COMMS-02` | `queued` | Lanzar rama `agent/idea-034-ascending-ice-chain` y simular cadena multiescala `exp32` |
| **`IDEA-035`** | Track C — Reconceptualizaciones No Metafóricas tipo FEC | Nota formal + `exp33` | `IDEA-033`, `IDEA-034`, `DOC-ZENODO`, `EXT-IDEA001`, `COMMS-02` | `queued` | Lanzar rama `agent/idea-035-nonmetaphorical-reconceptualizations` y ejecutar `exp33` |
| **`DOC-ZENODO`** | Backlog — *Companion Technical Note* LaTeX (Zenodo) | Publicación / LaTeX | `IDEA-033`, `IDEA-034`, `IDEA-035`, `EXT-IDEA001`, `COMMS-02` | `backlog` | Redactar borrador LaTeX consolidando Capas 15–18, arco TEEA `exp21`–`exp30` y `AX:AIC` |
| **`EXT-IDEA001`** | Backlog — Réplica externa `IDEA-001` (`MECH-CAND-006`) | Empírico LLM (`llama-vulkan`) | `IDEA-033`, `IDEA-034`, `IDEA-035`, `DOC-ZENODO`, `COMMS-02` | `backlog` | Evaluar `MECH-CAND-006` sobre TruthfulQA y HaluEval con protocolo de logprobs en Vulkan |
| **`COMMS-02`** | Backlog — Post #2 LinkedIn (Zenodo vs. ECIT v4) | Comunicación científica | `IDEA-033`, `IDEA-034`, `IDEA-035`, `DOC-ZENODO`, `EXT-IDEA001` | `backlog` | Redactar borrador siguiendo [`.agents/science_comms.md`](../.agents/science_comms.md) aclarando corte v3 vs. v4 |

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

---

## 3. Backlog Complementario (Tareas Paralelizables Identificadas)

Estas tres líneas no compiten por `exp31–exp33` y pueden lanzarse en paralelo con la Ola 1 en ramas independientes:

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
