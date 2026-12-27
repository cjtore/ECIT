# ECIT Bipartite Mechanism Graph (Experiments <-> Axioms & Chain Mechanisms)

Audited **12 experiments** across **21 cataloged mechanisms** (49 typed edges, 2 orphan mechanisms, 6 mechanisms under theoretical tension, 5 new candidates).

## 1. Bipartite Graph Overview

```mermaid
graph LR
    exp09_hydration_multiscale_chain["IDEA-011 (HYD)"]
    exp10_quorum_biofilm_chain["IDEA-012 (BIO)"]
    exp11_dictyostelium_multiscale["IDEA-013 (DIC)"]
    exp12_photosynthesis_forest_tipping["IDEA-014 (FOR)"]
    exp13_immuno_epidemiology_chain["IDEA-015 (IMM)"]
    exp14_sun_earth_moon_hub["IDEA-016 (AST)"]
    exp15_quantum_lindblad_darwinism["IDEA-017 (QNT)"]
    exp16_enaqt_photosynthesis_pilot["IDEA-018 (QBP)"]
    exp17_teea_ood_benchmark["IDEA-019 (TEEA)"]
    exp18_nonmarkovian_backflow["IDEA-020 (QNT)"]
    exp19_subdiffusion_crowded_cell["IDEA-021 (BIO)"]
    exp20_tidal_europa_habitability["IDEA-022 (AST)"]
    CH_CONTEXT_COLLAPSE(("CH:CONTEXT_COLLAPSE"))
    AX_AIC(("AX:AIC"))
    CH_PERSPECTIVE_NETWORK(("CH:PERSPECTIVE_NETWORK"))
    AX_TAU(("AX:TAU"))
    CH_CYCLICITY(("CH:CYCLICITY"))
    CH_SUBSUMPTION(("CH:SUBSUMPTION"))
    AX_APC(("AX:APC"))
    AX_AAS(("AX:AAS"))
    CH_FINITUDE(("CH:FINITUDE"))
    AX_ETA(("AX:ETA"))
    AX_NZM(("AX:NZM"))
    MECH_CAND_001(("MECH-CAND-001"))
    MECH_CAND_002(("MECH-CAND-002"))
    MECH_CAND_003(("MECH-CAND-003"))
    MECH_CAND_004(("MECH-CAND-004"))
    MECH_CAND_005(("MECH-CAND-005"))
    AX_RQA(("AX:RQA"))
    AX_ARS(("AX:ARS"))
    AX_AUH(("AX:AUH"))
    exp09_hydration_multiscale_chain -->|VALIDATED| CH_SUBSUMPTION
    exp09_hydration_multiscale_chain -->|VALIDATED| CH_CYCLICITY
    exp09_hydration_multiscale_chain -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp09_hydration_multiscale_chain -.->|REFINED| CH_FINITUDE
    exp10_quorum_biofilm_chain -->|VALIDATED| AX_AAS
    exp10_quorum_biofilm_chain -->|VALIDATED| CH_CYCLICITY
    exp10_quorum_biofilm_chain -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp10_quorum_biofilm_chain -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp10_quorum_biofilm_chain -->|VALIDATED| AX_AIC
    exp11_dictyostelium_multiscale -->|VALIDATED| AX_APC
    exp11_dictyostelium_multiscale -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp11_dictyostelium_multiscale -->|VALIDATED| CH_SUBSUMPTION
    exp11_dictyostelium_multiscale -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp11_dictyostelium_multiscale -.->|REFINED| AX_AIC
    exp11_dictyostelium_multiscale -.->|NEW_MECHANISM| MECH_CAND_005
    exp12_photosynthesis_forest_tipping -.->|REFINED| AX_AAS
    exp12_photosynthesis_forest_tipping -->|VALIDATED| CH_CYCLICITY
    exp12_photosynthesis_forest_tipping -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp12_photosynthesis_forest_tipping -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp12_photosynthesis_forest_tipping -.->|REFINED| AX_AIC
    exp13_immuno_epidemiology_chain -->|VALIDATED| AX_TAU
    exp13_immuno_epidemiology_chain -->|VALIDATED| AX_AAS
    exp13_immuno_epidemiology_chain -->|VALIDATED| CH_SUBSUMPTION
    exp13_immuno_epidemiology_chain -->|VALIDATED| CH_FINITUDE
    exp13_immuno_epidemiology_chain -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp14_sun_earth_moon_hub -->|VALIDATED| AX_ETA
    exp14_sun_earth_moon_hub -->|VALIDATED| CH_PERSPECTIVE_NETWORK
    exp14_sun_earth_moon_hub -->|VALIDATED| CH_CONTEXT_COLLAPSE
    exp14_sun_earth_moon_hub -.->|DISMISSED| AX_AIC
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
| `AX:AIC` (Consistencia Informacional (AIC)) | secondary_axiom | 3 | 2 | 1 | AST, BIO, DIC, FOR, QBP, QNT |
| `AX:APC` (Acoplamiento y Propagación Contextual (APC / Lente FEC)) | primary_axiom | 1 | 2 | 0 | BIO, DIC, QBP |
| `AX:AAS` (Autorregulación Asintótica y Biestabilidad (AAS)) | secondary_axiom | 2 | 1 | 0 | BIO, FOR, IMM |
| `AX:NZM` (Memoria Contextual No-Markoviana (Nakajima–Zwanzig, Capa 15)) | secondary_axiom | 1 | 1 | 0 | BIO, QNT |
| `AX:TAU` (Tiempo Relacional Regularizado (tau)) | secondary_axiom | 3 | 1 | 0 | IMM, QBP, QNT |
| `CH:FINITUDE` (Finitud Estructural y Cota Multiplicativa (T29)) | chain_mechanism | 1 | 1 | 0 | HYD, IMM |

## 3. Candidate New Mechanisms Surfaced by Experiments (ECIT v4 Watchlist)

- **`MECH-CAND-001` — Facilitación Asistida por Ruido / Ruptura de Estados Oscuros (ENAQT)** (edges=1, chains: QBP)
- **`MECH-CAND-002` — Memoria Positiva de Cola Pesada sin Backflow (Subdifusión Caputo)** (edges=1, chains: BIO)
- **`MECH-CAND-003` — Sustitución de Fuente FEC Preservando Ventana Habitable** (edges=1, chains: AST)
- **`MECH-CAND-004` — Discriminación OOD por Perturbación Contextual Dinámica** (edges=1, chains: TEEA)
- **`MECH-CAND-005` — Compuerta Conjuntiva Mixta por Carencia y Presencia (C_min Invertido)** (edges=1, chains: DIC)

## 4. Orphan Mechanisms (Defined in Theory, 0 Audited Experiments Yet)

- `AX:MRU` (primary_axiom): Meta-Axioma de Universalidad Relacional (Tríada ICE)
- `AX:PCP` (secondary_axiom): Principio de Creación de Orden y Cota Entrópica (PCP)

## 5. Deep-Thinking Reflections by Experiment

### `IDEA-011` — Cadena ICE Multi-Escala de Hidratación Global (N0–N6)
- **Unpredicted mechanism:** En la corrida acoplada el riego N6 anticipó completamente al control estomático biológico (stomatal_events=0 porque R_2(max)=0.6537 < 0.80), revelando una jerarquía de preempción entre retroalimentaciones rápidas/agronómicas y defensas fisiológicas.
- **Dominant R(t) collapse driver:** El término dominante fue la retroalimentación de riego N6 (47 eventos) acoplada al umbral de humedad del suelo; el control estomático quedó completamente ocioso en el régimen acoplado, y la caída instantánea por evento r2_irrig_mean_discharge_drop=-0.0314 fue levemente negativa pese a la reducción global de R_2(max) en -41.12%.
- **Falsifying boundary:** Sequía multianual que agote el reservorio N6 (reservoir <= 5 mm) impidiendo el riego, o calentamiento extremo que reduzca la nieve N3 a cero y desfase la recarga de primavera respecto de la demanda estival.

### `IDEA-012` — Wiki ICE (IDEA-012): Quorum Sensing y Biofilmes ↔ Película Hídrica
- **Unpredicted mechanism:** Ninguno nuevo fuera del catálogo (la difusión anómala en hidrogeles EPS hacinados se exploró luego en exp19 / MECH-CAND-002); reemplazar el proxy AM-GM por correlación total triádica de rangos normales + nulo circular confirmó acoplamiento triádico genuino (excess=2.9034 bits, p=0.0050).
- **Dominant R(t) collapse driver:** El colapso en ablación lo gobernó la pérdida conjunta del blindaje EPS contra antibiótico y de la retención hídrica (θ_min cayó de 0.1622 a 0.1366, cruzando C_min^hyd=0.16); la secreción basal de AHL sin amplificación cooperativa quedó ociosa para sostener M(t).
- **Falsifying boundary:** Subdifusión fraccional fuerte (α < 0.6 en hidrogel EPS denso, estudiada en exp19) que desplace el umbral de quórum S_crit por encima de la densidad celular alcanzable, o lavado convectivo rápido que reduzca A_eff < A_crit.

### `IDEA-013` — Wiki ICE (IDEA-013): Agregación Multicelular en Dictyostelium ↔ Agua y Presa Bacteriana
- **Unpredicted mechanism:** Compuerta C_min invertida por carencia de recurso acoplada en conjunción con una compuerta habilitadora de presencia (MECH-CAND-005): retirar BIO-N0 dispara la emergencia multicelular, mientras que retirar HYD-N2 la destruye.
- **Dominant R(t) collapse driver:** El colapso en la ablación lo gobernó el acoplamiento quimiotáctico χ·starv·∇cAMP; la difusión aleatoria de amebas (D_rho) y el ruido inicial de densidad quedaron completamente ociosos para nuclear agregados sin quimiotaxis (contraste 1.0371).
- **Falsifying boundary:** Sobrepoblación de fosfodiesterasa (GAMMA_CAMP alto) o subdifusión extracelular extrema (exp19) que atenúe ∇cAMP antes de formar ondas de relevo, o heterogeneidad espacial de nutrientes que impida cruzar C_min^starv de forma coherente.

### `IDEA-014` — Wiki ICE (IDEA-014): Cruce Semilla–Bosque–Clima ↔ Ciclo del Agua
- **Unpredicted mechanism:** Sensibilidad extrema del ancho de la ventana biestable: en el barrido de 28 puntos (paso ~0.12 mm/d), solo un punto (3.859 mm/d) superó ΔF > 0.25, mostrando que el régimen de histéresis en esta calibración es mucho más estrecho que una amplia meseta amazónica y coincide justo con el punto de prueba marginal (3.85 mm/d).
- **Dominant R(t) collapse driver:** El colapso en ablación fue gobernado por la pérdida del reciclaje biótico de precipitación (P_rec) y del sombreado del suelo, que disparó la mortalidad por percolación de fuego al abrirse el dosel; el reclutamiento por semillas (R_SEED=0.0022/d) quedó prácticamente ocioso para revertir la caída una vez cruzado el umbral de fuego.
- **Falsifying boundary:** Variabilidad interanual tipo ENSO de mayor amplitud (±1.5 mm/d) o deforestación directa que empuje el sistema fuera de la angosta ventana biestable (~3.86 mm/d) hacia una transición irreversible sin histéresis observable.

### `IDEA-015` — Cadena Inmuno-Epidemiología Multi-Escala (IMM)
- **Unpredicted mechanism:** Ninguno nuevo fuera del catálogo, pero reveló el puente no enlazado DIC <-> IMM por quimiotaxis compartida.
- **Dominant R(t) collapse driver:** Dominó el acoplamiento entre escalas rápidas inmunes y transmisión poblacional; los términos puramente internos no generan histéresis solos.
- **Falsifying boundary:** Evolución rápida de escape antigénico que reduzca stiffness_ratio por debajo de 100 o rompa la separación de escalas.

### `IDEA-016` — Wiki ICE (IDEA-016): Macro-Hub Astronómico Sol–Tierra–Luna (AST-N0..N3)
- **Unpredicted mechanism:** Ninguno nuevo fuera del catálogo (la sustitución de irradiancia solar por calentamiento de marea se descubrió luego en exp20 / MECH-CAND-003), pero la auditoría refutó el uso del estimador AIC 1D sin adimensionalización sobre canales cinemáticos en unidades físicas distintas.
- **Dominant R(t) collapse driver:** Cada ablación aislada demuestra que los forzamientos macro (distancia orbital r, oblicuidad ε y amplitud lunar M2) operan como parámetros de contorno ortogonales y unidireccionales; la componente solar S2 (0.29 m) por sí sola quedó ociosa para humectar la cota intermareal z=0.45 m.
- **Falsifying boundary:** Mundos oceánicos fuera de la zona habitable solar (como Europa y Encélado en exp20) donde la disipación orbital de marea sustituye por completo a AST-N0, o atmósferas con retroalimentación nube-albedo no lineal que desplacen la ventana de agua líquida respecto del modelo de albedo fijo.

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
