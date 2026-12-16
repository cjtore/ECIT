# Cola de Investigación ECIT (Vista Generada)

> **Fuente append-only:** `research/ideas_queue.jsonl` (no editar este `.md` a mano; agregar una nueva línea JSON al final del `.jsonl` y el Action regenera esta vista).

**Total de ideas:** 5 | `in_progress`: 2 | `queued`: 1 | `formalized`: 1 | `verified`: 1

## Resumen de Cola

| ID | Prioridad | Estado | Dominio | Título | Documento `.md` | Módulo Lean 4 |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| **IDEA-001** | P1 | `in_progress` | TEEA / Empirico | Benchmark no circular de TEEA v2 sobre TruthfulQA, HaluEval y Subdeterminacion | [`README.md`](../experiments/teea_prototype/README.md) | [`TEEA.lean`](../formalization/ECIT/TEEA.lean) |
| **IDEA-003** | P2 | `in_progress` | TEEA / Descubrimiento | Experimento de Estres Holografico de Frontera OOD y Cartografia de la Ignorancia | [`teea.md`](../theory/teea/teea.md) | [`TEEA.lean`](../formalization/ECIT/TEEA.lean) |
| **IDEA-005** | P3 | `queued` | Sistemas Complejos | Prototipo numerico Ising 2D: deteccion de transiciones de fase con PC(I) y disipacion PCP | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) | [`PCP.lean`](../formalization/ECIT/PCP.lean) |
| **IDEA-004** | P2 | `formalized` | PDEs / Fluidos | Auditoria, derivaciones y formalizacion Lean 4 de navier_stokes.md (regularizacion por tiempo relacional) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) | [`ForceEnergyField.lean`](../formalization/ECIT/ForceEnergyField.lean) |
| **IDEA-002** | P1 | `verified` | TEEA / Epistemologia Formal | Destilacion Ontologica en teea.md v2.0 y Lean 4 (Invariancia Ontologica vs. Cultural) | [`teea.md`](../theory/teea/teea.md) | [`TEEA.lean`](../formalization/ECIT/TEEA.lean) |

## Detalle de Hipótesis

### IDEA-001 — Benchmark no circular de TEEA v2 sobre TruthfulQA, HaluEval y Subdeterminacion (`in_progress`)
- **Dominio:** TEEA / Empirico | **Prioridad:** P1 | **Autor:** `cjtore` | **Actualizado:** `2026-12-14T22:00:00Z`
- **Hipótesis / Meta:** TEEA v2 (entropia semantica/logprobs + rigidez sobre desplazamiento de respuesta + T10 trans-sustrato) supera a perplejidad y confianza verbalizada en validacion cruzada 5-fold sobre datasets reales.
- **Última nota:** Codigo v2 empaquetado; pendiente corrida real en Ollama/API.

### IDEA-003 — Experimento de Estres Holografico de Frontera OOD y Cartografia de la Ignorancia (`in_progress`)
- **Dominio:** TEEA / Descubrimiento | **Prioridad:** P2 | **Autor:** `cjtore` | **Actualizado:** `2026-12-16T14:44:00Z`
- **Hipótesis / Meta:** Deformar la frontera contextual dV fuera de distribucion dispara F(C_dV) en convenciones culturales memorizadas pero mantiene acotada la reconstruccion en leyes ontologicas, permitiendo sugerir experimentos criticos.
- **Última nota:** Dataset de 30 casos + runner OOD y Cartografia de la Ignorancia en experiments/holographic_ood/; pendiente corrida real en Ollama/API.

### IDEA-005 — Prototipo numerico Ising 2D: deteccion de transiciones de fase con PC(I) y disipacion PCP (`queued`)
- **Dominio:** Sistemas Complejos | **Prioridad:** P3 | **Autor:** `cjtore` | **Actualizado:** `2026-12-14T22:04:00Z`
- **Hipótesis / Meta:** La tasa de disipacion -(R')^2 y la curvatura de la metrica hessiana g_ab anticipan el punto critico de Onsager en Ising 2D.
- **Última nota:** Validacion cuantitativa del funcional PCP en fisica estadistica.

### IDEA-004 — Auditoria, derivaciones y formalizacion Lean 4 de navier_stokes.md (regularizacion por tiempo relacional) (`formalized`)
- **Dominio:** PDEs / Fluidos | **Prioridad:** P2 | **Autor:** `cjtore` | **Actualizado:** `2026-12-16T16:40:00Z`
- **Hipótesis / Meta:** El reparametrizado d_tau = dt / sqrt(1 + (R')^2) y el acoplamiento acotado sin singularidades estabilizan regimenes de alto gradiente y se contrastan contra el blow-up en tiempo finito de Navier-Stokes 3D.
- **Última nota:** navier_stokes.md v2.0 (signo PDE corregido + ejemplo cuantitativo + estatus epistemico) + Lean 4 Capa 8 (T22-T25) en ECIT/NavierStokes.lean.

### IDEA-002 — Destilacion Ontologica en teea.md v2.0 y Lean 4 (Invariancia Ontologica vs. Cultural) (`verified`)
- **Dominio:** TEEA / Epistemologia Formal | **Prioridad:** P1 | **Autor:** `cjtore` | **Actualizado:** `2026-12-16T14:38:00Z`
- **Hipótesis / Meta:** Articulando el subgrupo estabilizador cultural (ASMB+ARS), la estabilidad holografica bajo deformaciones de frontera OOD (AUH) y la propagacion vertical de contradicciones (PCP+MRU), se separa formalmente I_ont de I_cult.
- **Última nota:** CI PASS en v3-lean-formalization con T1-T21 en verde y 0 warnings.
