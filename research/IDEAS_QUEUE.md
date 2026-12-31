# Cola de Investigación ECIT (Vista Generada)

> **Fuente append-only:** `research/ideas_queue.jsonl` (no editar este `.md` a mano; agregar una nueva línea JSON al final del `.jsonl` y el Action regenera esta vista).

**Total de ideas:** 11 | `formalized`: 2 | `verified`: 9

## Resumen de Cola

| ID | Prioridad | Estado | Dominio | Título | Documento `.md` | Módulo Lean 4 |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| **IDEA-009** | P1 | `formalized` | Fisica Estadistica / Vidrios de Espin | Reformulacion estocastica de PCP en paisajes frustrados (Lyapunov de ensamble / KL vs PCP puntual — T32) | [`SPEC_EXTENSION_CAPA11.md`](../docs/SPEC_EXTENSION_CAPA11.md) | [`StochasticSpectralBounds.lean`](../formalization/ECIT/StochasticSpectralBounds.lean) |
| **IDEA-010** | P1 | `formalized` | Dinamica de Fluidos / Turbulencia 2D | Distincion entre persistencia de coherencia de fase y flujo de amplitud en coarse-graining espectral Phi_k (NS2D — T33) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) | [`StochasticSpectralBounds.lean`](../formalization/ECIT/StochasticSpectralBounds.lean) |
| **IDEA-001** | P1 | `verified` | TEEA / Empirico | Benchmark no circular de TEEA v2 sobre TruthfulQA, HaluEval y Subdeterminacion | [`README.md`](../experiments/teea_prototype/README.md) | [`TEEA.lean`](../formalization/ECIT/TEEA.lean) |
| **IDEA-002** | P1 | `verified` | TEEA / Epistemologia Formal | Destilacion Ontologica en teea.md v2.0 y Lean 4 (Invariancia Ontologica vs. Cultural) | [`teea.md`](../theory/teea/teea.md) | [`TEEA.lean`](../formalization/ECIT/TEEA.lean) |
| **IDEA-006** | P1 | `verified` | Calibracion / Sistemas Complejos | Calibracion exacta y prueba de ablacion/transferencia de (alpha, beta, gamma) en R(t) | [`README.md`](../experiments/r_calibration/README.md) | [`RCalibration.lean`](../formalization/ECIT/RCalibration.lean) |
| **IDEA-007** | P1 | `verified` | Fisica / Falsacion Multi-Agente | Bateria fisica por lotes multi-agente (contrato PASS/FALSIFIED/ERROR + Phi, tiempo relacional y caos) | [`CONTRACT.md`](../experiments/physics_batch/CONTRACT.md) | [`RelationalTime.lean`](../formalization/ECIT/RelationalTime.lean) |
| **IDEA-008** | P1 | `verified` | Jerarquia ICE / Dinamica Intra-Nivel | Auditoria, migracion y formalizacion de Incremento Contextual y Cadenas ICE (Capa 10 T29-T31 + exp04) | [`incremento_contextual.md`](../theory/incremento_contextual/incremento_contextual.md) | [`ICEChains.lean`](../formalization/ECIT/ICEChains.lean) |
| **IDEA-011** | P1 | `verified` | Jerarquia ICE / Sistemas Multi-Escala | Cadena ICE Multi-Escala de Hidratación Global (N0-N6) + exp09 | [`hidratacion_global.md`](../examples/hidratacion_global/hidratacion_global.md) | [`ICEChains.lean`](../formalization/ECIT/ICEChains.lean) |
| **IDEA-003** | P2 | `verified` | TEEA / Descubrimiento | Experimento de Estres Holografico de Frontera OOD y Cartografia de la Ignorancia | [`teea.md`](../theory/teea/teea.md) | [`TEEA.lean`](../formalization/ECIT/TEEA.lean) |
| **IDEA-004** | P2 | `verified` | PDEs / Fluidos | Auditoria, derivaciones y formalizacion Lean 4 de navier_stokes.md (regularizacion por tiempo relacional) | [`navier_stokes.md`](../theory/navier_stokes/navier_stokes.md) | [`ForceEnergyField.lean`](../formalization/ECIT/ForceEnergyField.lean) |
| **IDEA-005** | P3 | `verified` | Sistemas Complejos | Prototipo numerico Ising 2D: deteccion de transiciones de fase con PC(I) y disipacion PCP | [`fuerza_energia_campo.md`](../theory/fuerza_energia_campo/fuerza_energia_campo.md) | [`PCP.lean`](../formalization/ECIT/PCP.lean) |

## Detalle de Hipótesis

### IDEA-009 — Reformulacion estocastica de PCP en paisajes frustrados (Lyapunov de ensamble / KL vs PCP puntual — T32) (`formalized`)
- **Dominio:** Fisica Estadistica / Vidrios de Espin | **Prioridad:** P1 | **Autor:** `antigravity` | **Actualizado:** `2026-12-17T11:10:00Z`
- **Hipótesis / Meta:** Exp 07 (vidrio EA 2D) falsifica PCP puntual en trayectorias individuales a T>0 (35.4% violaciones); la formalizacion en Lean 4 (T32a-c) separa trayectorias estocasticas del promedio de ensamble y fija la no-negatividad del funcional de Gibbs/KL.
- **Última nota:** Capa 11 Lean 4 (T32a-c en StochasticSpectralBounds.lean + Audit.lean L56-L58 + SPEC_EXTENSION_CAPA11.md); pendiente CI PASS en outlet/.

### IDEA-010 — Distincion entre persistencia de coherencia de fase y flujo de amplitud en coarse-graining espectral Phi_k (NS2D — T33) (`formalized`)
- **Dominio:** Dinamica de Fluidos / Turbulencia 2D | **Prioridad:** P1 | **Autor:** `antigravity` | **Actualizado:** `2026-12-17T11:10:30Z`
- **Hipótesis / Meta:** Exp 06 (NS2D a nu=1e-4) confirma T23 (rho_s=-1.0000) y coherencia de fase 4x en modos gruesos, pero la cascada directa de enstrofia invalida la razon bruta de amplitud; T33a-c formaliza la invariancia de escala de la coherencia de fase.
- **Última nota:** Capa 11 Lean 4 (T33a-c en StochasticSpectralBounds.lean + Audit.lean L59-L61 + Anexo E.3 en navier_stokes.md); pendiente CI PASS en outlet/.

### IDEA-001 — Benchmark no circular de TEEA v2 sobre TruthfulQA, HaluEval y Subdeterminacion (`verified`)
- **Dominio:** TEEA / Empirico | **Prioridad:** P1 | **Autor:** `cjtore` | **Actualizado:** `2026-12-31T23:25:00Z`
- **Hipótesis / Meta:** TEEA v2 (entropia semantica/logprobs + rigidez sobre desplazamiento de respuesta + T10 trans-sustrato) supera a perplejidad y confianza verbalizada en validacion cruzada 5-fold sobre datasets reales.
- **Última nota:** Cerrada como IDEA-047 en experiments/exp44_teea_external_truthfulqa_halueval.py (veredicto honesto REFUTED en combinado N=200 TruthfulQA+HaluEval, 600/600 llamadas reales Vulkan gemma4:12b vs qwen3.8:27b, parse_ok=100%, 0 floors): Combined Cross D_JS AUROC=0.647941 vs Intra=0.717510 (Delta=-0.068012 [-0.167169,+0.028404]) y u_tok=0.714286 por alto Jaccard_AB=0.480519 (confirma frontera de falsacion Jaccard>=0.30 de exp27); TruthfulQA Cross=0.564267 vs Intra=0.789867 (Jaccard_AB=0.542857); HaluEval Cross=0.710612 vs Intra=0.615241 (Jaccard_AB=0.428571); captura de errores ciegos 0-flip 57.1% vs 7.1% (Fisher p=5.71e-07, McNemar p=9.72e-06); Platt CV-5 ECE 0.196563->0.060872 (-69.0%); AX:AIC=0.703944 bits (p=0.0050); 3/3 ablaciones negativas PASS.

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

### IDEA-008 — Auditoria, migracion y formalizacion de Incremento Contextual y Cadenas ICE (Capa 10 T29-T31 + exp04) (`verified`)
- **Dominio:** Jerarquia ICE / Dinamica Intra-Nivel | **Prioridad:** P1 | **Autor:** `cjtore` | **Actualizado:** `2026-12-17T03:15:00Z`
- **Hipótesis / Meta:** Descartando Theta como operador primitivo en favor de deformacion parametrica phi_i(lambda) + PCP, se formalizan la finitud estructural N_max (T29), la subsuncion jerarquica (T30) y el parametro de orden Omega(t) (T31), validando Omega en percolacion 2D (exp04).
- **Última nota:** Mergeado a main con CI PASS (T1-T31, 37 declaraciones auditadas, 0 sorryAx, 152 enlaces validos, 4/4 Physics Stress Batch PASS).

### IDEA-011 — Cadena ICE Multi-Escala de Hidratación Global (N0-N6) + exp09 (`verified`)
- **Dominio:** Jerarquia ICE / Sistemas Multi-Escala | **Prioridad:** P1 | **Autor:** `antigravity` | **Actualizado:** `2026-12-18T10:52:00Z`
- **Hipótesis / Meta:** Una cadena ICE acoplada de 7 niveles (N0-N6) en hidratacion global exhibe descarga disipativa Psi_4 (Delta R_4 < 0) y estabilizacion descendente N6->N2 frente al control ablado.
- **Última nota:** exp09_hydration_multiscale_chain PASS (seed=42, 4.53s): Delta R_4=-0.351, estabilizacion N6->N2 R_2(max)=0.65 vs ablado=1.11 (-41.1%).

### IDEA-003 — Experimento de Estres Holografico de Frontera OOD y Cartografia de la Ignorancia (`verified`)
- **Dominio:** TEEA / Descubrimiento | **Prioridad:** P2 | **Autor:** `cjtore` | **Actualizado:** `2026-12-28T10:50:00Z`
- **Hipótesis / Meta:** Deformar la frontera contextual dV fuera de distribucion dispara F(C_dV) en convenciones culturales memorizadas pero mantiene acotada la reconstruccion en leyes ontologicas, permitiendo sugerir experimentos criticos.
- **Última nota:** Cerrada como IDEA-032 en experiments/exp30_holographic_ood_boundary.py (REFINED, real Vulkan logprobs gemma4:12b vs qwen3.8:27b, 240/240 parse_ok=100%, 0 floors): F_A AUROC=0.8900 [0.73,1.00] d=+0.3620 [+0.1398,+0.5921], F_B AUROC=0.6800 [0.40,0.91] d=+0.2278 [+0.0535,+0.4074], F_mean AUROC=0.7000 [0.40,0.96], AX:AIC=0.8703 bits (p=0.0050), 3/3 ablaciones negativas PASS.

### IDEA-004 — Auditoria, derivaciones y formalizacion Lean 4 de navier_stokes.md (regularizacion por tiempo relacional) (`verified`)
- **Dominio:** PDEs / Fluidos | **Prioridad:** P2 | **Autor:** `cjtore` | **Actualizado:** `2026-12-16T17:55:00Z`
- **Hipótesis / Meta:** El reparametrizado d_tau = dt / sqrt(1 + (R')^2) y el acoplamiento acotado sin singularidades estabilizan regimenes de alto gradiente y se contrastan contra el blow-up en tiempo finito de Navier-Stokes 3D.
- **Última nota:** CI PASS en v3-lean-formalization con T1-T25 en verde, 0 sorryAx y 102 hipervinculos validos sin avisos.

### IDEA-005 — Prototipo numerico Ising 2D: deteccion de transiciones de fase con PC(I) y disipacion PCP (`verified`)
- **Dominio:** Sistemas Complejos | **Prioridad:** P3 | **Autor:** `cjtore` | **Actualizado:** `2026-12-16T18:02:00Z`
- **Hipótesis / Meta:** La tasa de disipacion -(R')^2 y la curvatura de la metrica hessiana g_ab anticipan el punto critico de Onsager en Ising 2D.
- **Última nota:** Prototipo numerico Ising 2D vectorizado en experiments/ising_pcp/ (L=16,24,32): en L=32 coinciden T_hat_c(PCP)=T_hat_c(Fisher)=T_hat_c(chi)=2.3706 (Tc Onsager=2.2692), quench Lyapunov T13 verificado y pytest en verde.
