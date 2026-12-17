# Cola de Investigación ECIT (Vista Generada)

> **Fuente append-only:** `research/ideas_queue.jsonl` (no editar este `.md` a mano; agregar una nueva línea JSON al final del `.jsonl` y el Action regenera esta vista).

**Total de ideas:** 10 | `in_progress`: 2 | `queued`: 2 | `formalized`: 1 | `verified`: 5

## Resumen de Cola

| ID | Prioridad | Estado | Dominio | Título | Documento `.md` | Módulo Lean 4 |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| **IDEA-001** | P1 | `in_progress` | TEEA / Empirico | Benchmark no circular de TEEA v2 sobre TruthfulQA, HaluEval y Subdeterminacion | [`README.md`](../experiments/teea_prototype/README.md) | [`TEEA.lean`](../formalization/ECIT/TEEA.lean) |
| **IDEA-003** | P2 | `in_progress` | TEEA / Descubrimiento | Experimento de Estres Holografico de Frontera OOD y Cartografia de la Ignorancia | [`teea.md`](../theory/teea/teea.md) | [`TEEA.lean`](../formalization/ECIT/TEEA.lean) |
| **IDEA-009** | P1 | `queued` | Fisica Estadistica / Vidrios de Espin | Acotacion estocastica de PCP en paisajes frustrados (Lyapunov de ensamble / KL vs. trayectoria puntual) | [`pcp.md`](../theory/pcp/pcp.md) | [`PCP.lean`](../formalization/ECIT/PCP.lean) |
| **IDEA-010** | P2 | `queued` | PDEs / Fluidos | Coherencia de fase vs. flujo de enstrofia bajo coarse-graining espectral Phi_k en NS2D | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) | [`NavierStokes.lean`](../formalization/ECIT/NavierStokes.lean) |
| **IDEA-008** | P1 | `formalized` | Jerarquia ICE / Dinamica Intra-Nivel | Auditoria, migracion y formalizacion de Incremento Contextual y Cadenas ICE (Capa 10 T29-T31 + exp04) | [`incremento_contextual.md`](../theory/incremento_contextual/incremento_contextual.md) | [`ICEChains.lean`](../formalization/ECIT/ICEChains.lean) |
| **IDEA-002** | P1 | `verified` | TEEA / Epistemologia Formal | Destilacion Ontologica en teea.md v2.0 y Lean 4 (Invariancia Ontologica vs. Cultural) | [`teea.md`](../theory/teea/teea.md) | [`TEEA.lean`](../formalization/ECIT/TEEA.lean) |
| **IDEA-006** | P1 | `verified` | Calibracion / Sistemas Complejos | Calibracion exacta y prueba de ablacion/transferencia de (alpha, beta, gamma) en R(t) | [`README.md`](../experiments/r_calibration/README.md) | [`RCalibration.lean`](../formalization/ECIT/RCalibration.lean) |
| **IDEA-007** | P1 | `verified` | Fisica / Falsacion Multi-Agente | Bateria fisica por lotes multi-agente (contrato PASS/FALSIFIED/ERROR + Phi, tiempo relacional y caos) | [`CONTRACT.md`](../experiments/physics_batch/CONTRACT.md) | [`RelationalTime.lean`](../formalization/ECIT/RelationalTime.lean) |
| **IDEA-004** | P2 | `verified` | PDEs / Fluidos | Auditoria, derivaciones y formalizacion Lean 4 de navier_stokes.md (regularizacion por tiempo relacional) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) | [`ForceEnergyField.lean`](../formalization/ECIT/ForceEnergyField.lean) |
| **IDEA-005** | P3 | `verified` | Sistemas Complejos | Prototipo numerico Ising 2D: deteccion de transiciones de fase con PC(I) y disipacion PCP | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) | [`PCP.lean`](../formalization/ECIT/PCP.lean) |

## Detalle de Hipótesis

### IDEA-001 — Benchmark no circular de TEEA v2 sobre TruthfulQA, HaluEval y Subdeterminacion (`in_progress`)
- **Dominio:** TEEA / Empirico | **Prioridad:** P1 | **Autor:** `cjtore` | **Actualizado:** `2026-12-14T22:00:00Z`
- **Hipótesis / Meta:** TEEA v2 (entropia semantica/logprobs + rigidez sobre desplazamiento de respuesta + T10 trans-sustrato) supera a perplejidad y confianza verbalizada en validacion cruzada 5-fold sobre datasets reales.
- **Última nota:** Codigo v2 empaquetado; pendiente corrida real en Ollama/API.

### IDEA-003 — Experimento de Estres Holografico de Frontera OOD y Cartografia de la Ignorancia (`in_progress`)
- **Dominio:** TEEA / Descubrimiento | **Prioridad:** P2 | **Autor:** `cjtore` | **Actualizado:** `2026-12-16T14:44:00Z`
- **Hipótesis / Meta:** Deformar la frontera contextual dV fuera de distribucion dispara F(C_dV) en convenciones culturales memorizadas pero mantiene acotada la reconstruccion en leyes ontologicas, permitiendo sugerir experimentos criticos.
- **Última nota:** Dataset de 30 casos + runner OOD y Cartografia de la Ignorancia en experiments/holographic_ood/; pendiente corrida real en Ollama/API.

### IDEA-009 — Acotacion estocastica de PCP en paisajes frustrados (Lyapunov de ensamble / KL vs. trayectoria puntual) (`queued`)
- **Dominio:** Fisica Estadistica / Vidrios de Espin | **Prioridad:** P1 | **Autor:** `antigravity` | **Actualizado:** `2026-12-17T04:05:00Z`
- **Hipótesis / Meta:** Tras la falsacion de PCP puntual y q_EA de trayectoria unica en vidrio EA 2D (exp07: 35.4% y 37.5% violaciones), el PCP debe formularse a nivel de ensamble (energia libre F[p_t] o divergencia KL de Fokker-Planck), acotando las excursiones puntuales por relaciones de fluctuacion.
- **Última nota:** Propuesta generada por Antigravity Sweep 01 a partir de FALSIFIED en exp07_spin_glass_adversarial.

### IDEA-010 — Coherencia de fase vs. flujo de enstrofia bajo coarse-graining espectral Phi_k en NS2D (`queued`)
- **Dominio:** PDEs / Fluidos | **Prioridad:** P2 | **Autor:** `antigravity` | **Actualizado:** `2026-12-17T04:05:01Z`
- **Hipótesis / Meta:** En NS2D a baja viscosidad (exp06, nu=1e-4), dtau/dt sigue exactamente 2*nu*P (rho_s=-1.0000) y C_low >> C_high (+0.20), pero la cascada directa eleva Z_high/Z_high(0)=1.11; la persistencia bajo Phi_k debe definirse via coherencia de fase espectral y no via amplitud de banda.
- **Última nota:** Propuesta generada por Antigravity Sweep 01 a partir de FALSIFIED en exp06_ns2d_pseudospectral.

### IDEA-008 — Auditoria, migracion y formalizacion de Incremento Contextual y Cadenas ICE (Capa 10 T29-T31 + exp04) (`formalized`)
- **Dominio:** Jerarquia ICE / Dinamica Intra-Nivel | **Prioridad:** P1 | **Autor:** `cjtore` | **Actualizado:** `2026-12-17T01:38:00Z`
- **Hipótesis / Meta:** Descartando Theta como operador primitivo en favor de deformacion parametrica phi_i(lambda) + PCP, se formalizan la finitud estructural N_max (T29), la subsuncion jerarquica (T30) y el parametro de orden Omega(t) (T31), validando Omega en percolacion 2D (exp04).
- **Última nota:** Capa 10 Lean 4 (T29-T31) + dos documentos auditados en theory/ + exp04 percolacion 2D (PASS, p_hat=0.59 vs pc=0.5927); pendiente CI PASS en outlet/.

### IDEA-002 — Destilacion Ontologica en teea.md v2.0 y Lean 4 (Invariancia Ontologica vs. Cultural) (`verified`)
- **Dominio:** TEEA / Epistemologia Formal | **Prioridad:** P1 | **Autor:** `cjtore` | **Actualizado:** `2026-12-16T14:38:00Z`
- **Hipótesis / Meta:** Articulando el subgrupo estabilizador cultural (ASMB+ARS), la estabilidad holografica bajo deformaciones de frontera OOD (AUH) y la propagacion vertical de contradicciones (PCP+MRU), se separa formalmente I_ont de I_cult.
- **Última nota:** CI PASS en v3-lean-formalization con T1-T21 en verde y 0 warnings.

### IDEA-006 — Calibracion exacta y prueba de ablacion/transferencia de (alpha, beta, gamma) en R(t) (`verified`)
- **Dominio:** Calibracion / Sistemas Complejos | **Prioridad:** P1 | **Autor:** `cjtore` | **Actualizado:** `2026-12-17T00:45:00Z`
- **Hipótesis / Meta:** En sistemas conocidos (Langevin/Onsager-Machlup y Kalman-Bucy), (alpha, beta, gamma) quedan fijados sin ajuste libre (ligadura de Einstein beta*gamma = mu/4 y cociente R_obs/Q); en dominios indeterminados (Kuramoto OOD), la adimensionalizacion log1p estabiliza la transferencia zero-shot con pesos congelados.
- **Última nota:** CI PASS en v3-lean-formalization con T1-T28 en verde, 0 sorryAx y calibracion Langevin/Kalman + Kuramoto OOD validada.

### IDEA-007 — Bateria fisica por lotes multi-agente (contrato PASS/FALSIFIED/ERROR + Phi, tiempo relacional y caos) (`verified`)
- **Dominio:** Fisica / Falsacion Multi-Agente | **Prioridad:** P1 | **Autor:** `cjtore` | **Actualizado:** `2026-12-17T00:46:00Z`
- **Hipótesis / Meta:** Una matriz paralela en GitHub Actions con contrato estandar (PASS/FALSIFIED/ERROR) permite estresar Phi (Kadanoff), tiempo relacional (Van der Pol rigido y Burgers 1D) y limites en caos (Lorenz 63), y recibir experimentos externos de Antigravity o DeepSeek Harness.
- **Última nota:** Physics Stress Batch PASS en GitHub Actions (3/3 experimentos de choque: Kadanoff Phi, Van der Pol/Burgers tau, Lorenz 63 caos).

### IDEA-004 — Auditoria, derivaciones y formalizacion Lean 4 de navier_stokes.md (regularizacion por tiempo relacional) (`verified`)
- **Dominio:** PDEs / Fluidos | **Prioridad:** P2 | **Autor:** `cjtore` | **Actualizado:** `2026-12-16T17:55:00Z`
- **Hipótesis / Meta:** El reparametrizado d_tau = dt / sqrt(1 + (R')^2) y el acoplamiento acotado sin singularidades estabilizan regimenes de alto gradiente y se contrastan contra el blow-up en tiempo finito de Navier-Stokes 3D.
- **Última nota:** CI PASS en v3-lean-formalization con T1-T25 en verde, 0 sorryAx y 102 hipervinculos validos sin avisos.

### IDEA-005 — Prototipo numerico Ising 2D: deteccion de transiciones de fase con PC(I) y disipacion PCP (`verified`)
- **Dominio:** Sistemas Complejos | **Prioridad:** P3 | **Autor:** `cjtore` | **Actualizado:** `2026-12-16T18:02:00Z`
- **Hipótesis / Meta:** La tasa de disipacion -(R')^2 y la curvatura de la metrica hessiana g_ab anticipan el punto critico de Onsager en Ising 2D.
- **Última nota:** Prototipo numerico Ising 2D vectorizado en experiments/ising_pcp/ (L=16,24,32): en L=32 coinciden T_hat_c(PCP)=T_hat_c(Fisher)=T_hat_c(chi)=2.3706 (Tc Onsager=2.2692), quench Lyapunov T13 verificado y pytest en verde.
