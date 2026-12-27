# ECIT Bipartite Mechanism Graph (Experiments <-> Axioms & Chain Mechanisms)

Audited **7 experiments** across **20 cataloged mechanisms** (25 typed edges, 3 orphan mechanisms, 3 mechanisms under theoretical tension, 4 new candidates).

## 1. Bipartite Graph Overview

```mermaid
graph LR
    exp13_immuno_epidemiology_chain["IDEA-015 (IMM)"]
    exp15_quantum_lindblad_darwinism["IDEA-017 (QNT)"]
    exp16_enaqt_photosynthesis_pilot["IDEA-018 (QBP)"]
    exp17_teea_ood_benchmark["IDEA-019 (TEEA)"]
    exp18_nonmarkovian_backflow["IDEA-020 (QNT)"]
    exp19_subdiffusion_crowded_cell["IDEA-021 (BIO)"]
    exp20_tidal_europa_habitability["IDEA-022 (AST)"]
    AX_TAU(("AX:TAU"))
    CH_CONTEXT_COLLAPSE(("CH:CONTEXT_COLLAPSE"))
    AX_APC(("AX:APC"))
    AX_AIC(("AX:AIC"))
    AX_NZM(("AX:NZM"))
    MECH_CAND_001(("MECH-CAND-001"))
    MECH_CAND_002(("MECH-CAND-002"))
    MECH_CAND_003(("MECH-CAND-003"))
    MECH_CAND_004(("MECH-CAND-004"))
    CH_FINITUDE(("CH:FINITUDE"))
    CH_PERSPECTIVE_NETWORK(("CH:PERSPECTIVE_NETWORK"))
    CH_SUBSUMPTION(("CH:SUBSUMPTION"))
    AX_RQA(("AX:RQA"))
    AX_AAS(("AX:AAS"))
    AX_ARS(("AX:ARS"))
    AX_AUH(("AX:AUH"))
    AX_ETA(("AX:ETA"))
    exp13_immuno_epidemiology_chain -->|VALIDATED| AX_TAU
    exp13_immuno_epidemiology_chain -->|VALIDATED| AX_AAS
    exp13_immuno_epidemiology_chain -->|VALIDATED| CH_SUBSUMPTION
    exp13_immuno_epidemiology_chain -->|VALIDATED| CH_FINITUDE
    exp13_immuno_epidemiology_chain -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp15_quantum_lindblad_darwinism -->|VALIDATED| AX_RQA
    exp15_quantum_lindblad_darwinism -->|VALIDATED| AX_AIC
    exp15_quantum_lindblad_darwinism -->|VALIDATED| AX_TAU
    exp15_quantum_lindblad_darwinism -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp16_enaqt_photosynthesis_pilot -->|VALIDATED| AX_AIC
    exp16_enaqt_photosynthesis_pilot -->|VALIDATED| AX_TAU
    exp16_enaqt_photosynthesis_pilot -.->|REFINED| AX_APC
    exp16_enaqt_photosynthesis_pilot -.->|NEW_MECHANISM| MECH_CAND_001
    exp17_teea_ood_benchmark -->|VALIDATED| AX_ARS
    exp17_teea_ood_benchmark -->|VALIDATED| AX_AUH
    exp17_teea_ood_benchmark -.->|NEW_MECHANISM| MECH_CAND_004
    exp18_nonmarkovian_backflow -.->|REFINED| AX_TAU
    exp18_nonmarkovian_backflow -->|VALIDATED| AX_NZM
    exp19_subdiffusion_crowded_cell -.->|REFINED| AX_APC
    exp19_subdiffusion_crowded_cell -.->|REFINED| AX_NZM
    exp19_subdiffusion_crowded_cell -.->|NEW_MECHANISM| MECH_CAND_002
    exp20_tidal_europa_habitability -->|VALIDATED| AX_ETA
    exp20_tidal_europa_habitability -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp20_tidal_europa_habitability -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp20_tidal_europa_habitability -.->|NEW_MECHANISM| MECH_CAND_003
```

## 2. Theoretical Tension (Refined or Dismissed Mechanisms)

| Mechanism | Layer | Validated | Refined | Dismissed | Chains |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `AX:APC` (Acoplamiento y Propagación Contextual (APC / Lente FEC)) | primary_axiom | 0 | 2 | 0 | BIO, QBP |
| `AX:NZM` (Memoria Contextual No-Markoviana (Nakajima–Zwanzig, Capa 15)) | secondary_axiom | 1 | 1 | 0 | BIO, QNT |
| `AX:TAU` (Tiempo Relacional Regularizado (tau)) | secondary_axiom | 3 | 1 | 0 | IMM, QBP, QNT |

## 3. Candidate New Mechanisms Surfaced by Experiments (ECIT v4 Watchlist)

- **`MECH-CAND-001` — Facilitación Asistida por Ruido / Ruptura de Estados Oscuros (ENAQT)** (edges=1, chains: QBP)
- **`MECH-CAND-002` — Memoria Positiva de Cola Pesada sin Backflow (Subdifusión Caputo)** (edges=1, chains: BIO)
- **`MECH-CAND-003` — Sustitución de Fuente FEC Preservando Ventana Habitable** (edges=1, chains: AST)
- **`MECH-CAND-004` — Discriminación OOD por Perturbación Contextual Dinámica** (edges=1, chains: TEEA)

## 4. Orphan Mechanisms (Defined in Theory, 0 Audited Experiments Yet)

- `AX:MRU` (primary_axiom): Meta-Axioma de Universalidad Relacional (Tríada ICE)
- `AX:PCP` (secondary_axiom): Principio de Creación de Orden y Cota Entrópica (PCP)
- `CH:CYCLICITY` (chain_mechanism): Ciclicidad y Auto-Replicación Generalizada

## 5. Deep-Thinking Reflections by Experiment

### `IDEA-015` — Cadena Inmuno-Epidemiología Multi-Escala (IMM)
- **Unpredicted mechanism:** Ninguno nuevo fuera del catálogo, pero reveló el puente no enlazado DIC <-> IMM por quimiotaxis compartida.
- **Dominant R(t) collapse driver:** Dominó el acoplamiento entre escalas rápidas inmunes y transmisión poblacional; los términos puramente internos no generan histéresis solos.
- **Falsifying boundary:** Evolución rápida de escape antigénico que reduzca stiffness_ratio por debajo de 100 o rompa la separación de escalas.

### `IDEA-017` — Decoherencia de Lindblad, Darwinismo Cuántico y Localización Zeno/Hund
- **Unpredicted mechanism:** La estabilidad por redundancia distribuida en el baño mostró isomorfismo estructural con reciclaje húmedo FOR-N4.
- **Dominant R(t) collapse driver:** Dominó la tasa de disipación contextual gamma; en el límite unitario el sistema oscila sin estabilizar invariancia clásica.
- **Falsifying boundary:** Baño estructurado no-markoviano con memoria (explorado luego en exp18).

### `IDEA-018` — Fotosíntesis Cuántica y Transporte Asistido por Entorno (ENAQT)
- **Unpredicted mechanism:** Facilitación por ruido óptimo (ENAQT / MECH-CAND-001): el documento maestro trataba el ruido principalmente como perturbación erosiva y no como liberador de estados oscuros.
- **Dominant R(t) collapse driver:** Al retirar el sumidero (kappa=0) la eficiencia cae a 0.000; al retirar el ruido (gamma=0) queda atrapado en estado oscuro (0.464).
- **Falsifying boundary:** Topología lineal 1D sin interferencia destructiva (donde ENAQT desaparece, confirmado durante el desarrollo).

### `IDEA-019` — Simulación Calibrada de Estabilidad Epistémica TEEA y Colapso OOD
- **Unpredicted mechanism:** Discriminación frente a atajos compartidos correlacionados (rho=0.9) donde promediar modelos estáticos falla al nivel del azar.
- **Dominant R(t) collapse driver:** Sin perturbaciones contextuales (static_single=0.4981), R_epist pierde totalmente capacidad discriminativa.
- **Falsifying boundary:** Evaluación sobre respuestas reales de LLMs en TruthfulQA / Claude Conjectures donde las perturbaciones puedan inducir sesgos sistemáticos propios.

### `IDEA-020` — Frontera Cuántica No-Markoviana con Backflow de Información (BLP)
- **Unpredicted mechanism:** Requirió formalizar explícitamente la Capa 15 (NonMarkovianMemory.lean) para separar localidad temporal markoviana de memoria con cambio de signo.
- **Dominant R(t) collapse driver:** Al aplanar el espectro del baño (límite GKSL), BLP N colapsa exactamente a 0.0000.
- **Falsifying boundary:** Acoplamiento a temperatura finita con múltiples modos incoherentes que borren los intervalos gamma(t)<0.

### `IDEA-021` — Subdifusión Anómala de Caputo en Biofilmes EPS y Citoplasmas Hacinados
- **Unpredicted mechanism:** Bifurcación formal entre memoria positiva (Caputo, N=0) y memoria con cambio de signo (Nakajima–Zwanzig, N>0).
- **Dominant R(t) collapse driver:** Al fijar alpha=1.0 la cola de memoria desaparece (mem_tail=0.0) y se recuperan exactamente los umbrales clásicos BIO-N1/DIC-N1.
- **Falsifying boundary:** Transporte activo dirigido (motores moleculares) que introduzca superdifusión (alpha > 1) en lugar de subdifusión.

### `IDEA-022` — Calentamiento por Marea y Habitabilidad Subsuperficial en Europa y Encélado
- **Unpredicted mechanism:** Equivalencia funcional por sustitución de primitiva energética FEC (MECH-CAND-003).
- **Dominant R(t) collapse driver:** La excentricidad orbital e gobierna el flujo de calor q_tidal; con e=0 el sistema colapsa a hielo sólido.
- **Falsifying boundary:** Circularización orbital rápida sin resonancia de Laplace que mantenga e dentro de [0.00741, 0.02577].
