---
title: "Wiki ICE — Grafo de Cadenas Acopladas Multi-Escala (10⁻¹¹ m a 10¹¹ m)"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Wiki ICE — Grafo de Cadenas Acopladas Multi-Escala ($10^{-11}\,\text{m}$ a $10^{11}\,\text{m}$)

La **Wiki ICE** articula las cadenas verificadas de ECIT en un **entramado relacional unificado de 22 órdenes de magnitud espaciales**, desde la **decoherencia cuántica y el Darwinismo Cuántico (`QNT`, $10^{-11}\,\text{m}$)** hasta la mecánica orbital del sistema **Sol–Tierra–Luna (`AST`, $10^{11}\,\text{m}$)**, convergiendo sobre la química del agua (**`HYD`**) y tres dominios de vida terrestre (**Bosque–Clima `FOR`**, **Biofilmes `BIO`** y **Agregación Multicelular `DIC`**). Cada arista del grafo declara un cruce verificable donde una emergencia de una cadena actúa como **contexto mínimo habilitador ($`C_{\min}`$)** o forzamiento periódico de otra.

## Mapa Maestro de Cruces Activos (8 Cadenas en `PASS`)

```mermaid
flowchart TB
  subgraph QNT["Base Cuántica QNT · Lindblad y Darwinismo (IDEA-017, 10⁻¹¹ m)"]
    QNT0["QNT-N0: Superposición unitaria aislada (γ=0)"]
    QNT1["QNT-N1: Decoherencia Lindblad y C_rel monótona"]
    QNT2["QNT-N2: Darwinismo Cuántico (meseta R₀.₀₅=12)"]
    QNT3["QNT-N3: Localización conformacional Zeno/Hund"]
    QNT0 --> QNT1 --> QNT2 --> QNT3
  end

  subgraph QBP["Piloto Frontera QBP · Fotosíntesis ENAQT (IDEA-018, 10⁻⁹ m)"]
    QBP0["QBP-N0: Excitón FMO y estado oscuro |−⟩"]
    QBP1["QBP-N1: Ventana ENAQT (η=0.870, +40.7 pp)"]
    QBP2["QBP-N2: Centro de reacción (κ > 0)"]
    QBP0 --> QBP1 --> QBP2
  end

  subgraph AST["Macro-Hub AST · Sol–Tierra–Luna (IDEA-016, 10¹¹ m)"]
    AST0["AST-N0: Equilibrio radiativo 1 AU (287.6 K)"]
    AST1["AST-N1: Rotación 24h (día/noche)"]
    AST2["AST-N2: Traslación 365.25d + eje 23.44° (estaciones)"]
    AST3["AST-N3: Órbita lunar 29.53d (mareas M2+S2)"]
  end

  subgraph HYD["Hub HYD · Hidratación Global (IDEA-011, 10⁻¹⁰–10⁷ m)"]
    HYD0["HYD-N0: Enlace de hidrógeno y dipolo H₂O"]
    HYD1["HYD-N1: Agua líquida y γ(T)"]
    HYD2["HYD-N2: Humedad suelo/película θ(t)"]
    HYD4["HYD-N4: Vapor atmosférico y nubes"]
    HYD5["HYD-N5: Clima y precipitación regional"]
    HYD0 --> HYD1 --> HYD2 --> HYD4 --> HYD5
  end

  subgraph FOR["Cadena FOR · Bosque–Clima (IDEA-014)"]
    FOR0["FOR-N0: Semilla (C_min^germ)"]
    FOR1["FOR-N1/N2: Fotosíntesis y xilema"]
    FOR3["FOR-N3: Dosel F(t) (AAS)"]
    FOR4["FOR-N4: Reciclaje húmedo"]
    FOR0 --> FOR1 --> FOR3 --> FOR4
  end

  subgraph BIO["Cadena BIO · Biofilmes (IDEA-012)"]
    BIO0["BIO-N0: Bacterias y AHL"]
    BIO1["BIO-N1: Quorum Sensing"]
    BIO2["BIO-N2: Hidrogel EPS M(t)"]
    BIO0 --> BIO1 --> BIO2
  end

  subgraph DIC["Cadena DIC · Dictyostelium (IDEA-013)"]
    DIC0["DIC-N0: Amebas solitarias"]
    DIC1["DIC-N1: Señal cAMP"]
    DIC2["DIC-N2/N4: Agregación y esporas"]
    DIC0 --> DIC1 --> DIC2
  end

  subgraph IMM["Cadena IMM · Inmuno-Epidemiología (IDEA-015, 10⁻⁵–10⁴ m)"]
    IMM0["IMM-N0: Dinámica viral e inmunidad innata (3 h)"]
    IMM1["IMM-N1: Escape inmune y β(V) (stiffness=1440)"]
    IMM2["IMM-N2: Onda SIRS e histéresis multi-escala (180 d)"]
    IMM0 --> IMM1 --> IMM2
    IMM2 -- "Re-exposición φ_env·I" --> IMM1
  end

  QNT1 -- "Dinámica abierta GKSL" --> QBP0
  AST1 -- "Fotones PAR" --> QBP0
  QBP2 -- "Captura ENAQT (η=0.87)" --> FOR1

  QNT3 -- "C_min^loc (geometría molecular estable)" --> HYD0

  AST0 -- "C_min^hab (273–373 K)" --> HYD1
  AST1 -- "Ciclo diurno PAR" --> FOR1
  AST2 -- "Estaciones ΔQ=333 W/m²" --> HYD5
  AST2 -- "Fenología estacional" --> FOR3
  AST3 -- "Mareas vivas/muertas (intermareal)" --> HYD2

  HYD2 -- "C_min^germ (θ>0.22)" --> FOR0
  FOR4 -- "Reciclaje lluvia" --> HYD5
  FOR3 -- "Sombreado (-60% evap)" --> HYD2

  HYD2 -- "C_min^hyd (θ>0.16)" --> BIO1
  BIO2 -- "Retención hídrica EPS" --> HYD2

  HYD2 -- "C_min^hyd (difusión cAMP)" --> DIC1
  BIO0 -- "C_min^starv (presa<0.25)" --> DIC0
  BIO0 -- "Carga patógena inicial" --> IMM0
```

## Registro de Cadenas Verificadas

| ID Cadena | Documento Wiki | Experimento | Cruces $`C_{\min}`$ entrantes | Salidas / retroalimentaciones | Estatus |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **QNT (`N0`–`N3`)** | [`decoherencia_darwinismo_cuantico.md`](decoherencia_darwinismo_cuantico/decoherencia_darwinismo_cuantico.md) | [`exp15_quantum_lindblad_darwinism.py`](../experiments/physics_batch/exp15_quantum_lindblad_darwinism.py) | Entorno abierto GKSL ($`\gamma > C_{\min}^{\text{dec}}`$), $`N_E=24`$ fragmentos | Estados puntero, meseta objetiva ($`R_{0.05}=12.0`$) y localización molecular (`HYD-N0`) | `PASS` |
| **QBP (`N0`–`N2`)** | [`fotosintesis_cuantica_enaqt.md`](fotosintesis_cuantica_enaqt/fotosintesis_cuantica_enaqt.md) | [`exp16_enaqt_photosynthesis_pilot.py`](../experiments/physics_batch/exp16_enaqt_photosynthesis_pilot.py) | `QNT-N1` (Lindblad), `AST-N1` (PAR), ruptura de `PRIM:CO2_O2` | Ventana ENAQT (`+40.7 pp`) $\to$ `FOR-N1` (centro de reacción) | `PASS` |
| **AST (`N0`–`N3`)** | [`sistema_sol_tierra_luna.md`](sistema_sol_tierra_luna/sistema_sol_tierra_luna.md) | [`exp14_sun_earth_moon_hub.py`](../experiments/physics_batch/exp14_sun_earth_moon_hub.py) | Irradiancia $`S_0`$, distancia $1\,\text{AU}$, oblicuidad $23.44^\circ$, gravedad lunar | Ventana habitable (`HYD-N1`), día/noche (`FOR-N1`), estaciones (`HYD-N5`, `FOR-N3`), mareas (`HYD-N2`) | `PASS` |
| **HYD (`N0`–`N6`)** | [`hidratacion_global.md`](hidratacion_global/hidratacion_global.md) | [`exp09_hydration_multiscale_chain.py`](../experiments/physics_batch/exp09_hydration_multiscale_chain.py) | `QNT-N3`, `AST-N0/N2/N3`, sombreado (`FOR-N3`), reciclaje (`FOR-N4`), hidrogel (`BIO-N2`) | Agua líquida (`HYD-N1`), humedad $\theta(t)$ (`HYD-N2`), lluvia (`HYD-N5`) | `PASS` |
| **FOR (`N0`–`N4`)** | [`bosque_ciclo_hidrologico.md`](bosque_ciclo_hidrologico/bosque_ciclo_hidrologico.md) | [`exp12_photosynthesis_forest_tipping.py`](../experiments/physics_batch/exp12_photosynthesis_forest_tipping.py) | `AST-N1/N2`, `HYD-N2` ($\theta > 0.22$), `HYD-N1` | `FOR-N4` $\to$ `HYD-N5` (reciclaje), `FOR-N3` $\to$ `HYD-N2` (sombreado) | `PASS` |
| **BIO (`N0`–`N4`)** | [`biofilm_quorum_sensing.md`](biofilm_quorum_sensing/biofilm_quorum_sensing.md) | [`exp10_quorum_biofilm_chain.py`](../experiments/physics_batch/exp10_quorum_biofilm_chain.py) | `HYD-N1/N2` ($\theta > 0.16$), mareas (`AST-N3`) | `BIO-N2` $\to$ `HYD-N2` (retención EPS), `BIO-N0` $\to$ `DIC-N0` (presa) | `PASS` |
| **DIC (`N0`–`N4`)** | [`dictyostelium_agregacion.md`](dictyostelium_agregacion/dictyostelium_agregacion.md) | [`exp11_dictyostelium_multiscale.py`](../experiments/physics_batch/exp11_dictyostelium_multiscale.py) | `HYD-N2` ($\theta > 0.16$) + `BIO-N0` (presa $< 0.25$) | Agregación Keller–Segel y esporulación (`DIC-N4`) | `PASS` |
| **IMM (`N0`–`N2`)** | [`inmuno_epidemiologia.md`](inmuno_epidemiologia/inmuno_epidemiologia.md) | [`exp13_immuno_epidemiology_chain.py`](../experiments/exp13_immuno_epidemiology_chain.py) | `BIO-N0`, `PRIM:CELL_MEMBRANE_METABOLISM`, `PRIM:FICK_DIFFUSION_AQUEOUS` | Escape viral $\beta(V)$, tiempo relacional $\tau$ (`stiffness=1440`) e histéresis SIRS ($`\Delta I = 0.0655`$) | `PASS` |

## Trazabilidad Teórica Común

Todas las cadenas del grafo comparten la misma base formal verificada en Lean 4: compuertas $`C_{\min}`$ ([`exists_min_context`](../formalization/ECIT/Triad.lean#L94), `T5`), finitud y subsunción ([`chain_length_bound`](../formalization/ECIT/ICEChains.lean#L31), [`subsumption_chain_preserves_R`](../formalization/ECIT/ICEChains.lean#L47), `T29–T30`), autoorganización adaptativa AAS ([`aas_logistic_equilibria`](../formalization/ECIT/SecondaryAxioms.lean#L52), [`aas_upper_boundary_invariant`](../formalization/ECIT/SecondaryAxioms.lean#L88), `T37`) y sinergia informacional AIC ([`aic_lower_bound_log2_three`](../formalization/ECIT/InformationalConsistency.lean#L88), `T39`).

## Próximos Frentes Planificados

- **Protocolo TEEA (`docs/`):** Formalización del bucle epistémico de destilación ontológica asistida por espacio latente (Humano + LLM + Lean 4 + falsación numérica).
- **Fronteras abiertas (`IDEA-019`–`IDEA-022`):** Benchmark OOD de TEEA, backflow cuántico no-markoviano (`QNT`), subdifusión anómala (`BIO`/`DIC`) y calentamiento por marea en Europa/Encélado (`AST`+`HYD`).
