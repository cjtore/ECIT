---
title: "Wiki ICE — Grafo de Cadenas Acopladas Multi-Escala"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Wiki ICE — Grafo de Cadenas Acopladas Multi-Escala

La **Wiki ICE** organiza las cadenas verificadas de ECIT como un **grafo relacional vivo**, donde los invariantes emergentes de una cadena ingresan explícitamente como **contexto mínimo habilitador ($C_{\min}$)** de otras cadenas y las emergencias macroscópicas cierran **bucles de retroalimentación entre escalas**.

Actualmente la red activa integra **4 cadenas verificadas en `PASS`**: el hub hídrico **`HYD`** conecta simultáneamente a **Bosque–Clima (`FOR`)**, **Biofilmes (`BIO`)** y **Agregación Multicelular en *Dictyostelium* (`DIC`)** —esta última cruzada doblemente con `HYD-N2` (medio acuoso para ondas cAMP) y con `BIO-N0` (agotamiento de presa bacteriana como disparo $C_{\min}^{	ext{starv}}$).

## Mapa de Cruces Activos

```mermaid
flowchart LR
  subgraph HYD["Cadena HYD · Hidratación Global (IDEA-011)"]
    HYD1["HYD-N1: Agua líquida y γ(T)"]
    HYD2["HYD-N2: Humedad de suelo/película θ(t)"]
    HYD4["HYD-N4: Vapor atmosférico y nubes"]
    HYD5["HYD-N5: Precipitación y clima regional"]
    HYD1 --> HYD2 --> HYD4 --> HYD5
  end

  subgraph FOR["Cadena FOR · Semilla–Bosque–Clima (IDEA-014)"]
    FOR0["FOR-N0: Germinación semilla (C_min^germ)"]
    FOR1["FOR-N1/N2: Fotosíntesis y xilema"]
    FOR3["FOR-N3: Dosel forestal F(t) (AAS)"]
    FOR4["FOR-N4: Reciclaje atmosférico"]
    FOR0 --> FOR1 --> FOR3 --> FOR4
  end

  subgraph BIO["Cadena BIO · Quorum Sensing y Biofilmes (IDEA-012)"]
    BIO0["BIO-N0: Biomasa bacteriana y AHL"]
    BIO1["BIO-N1: Interruptor Quorum (C_min^QS)"]
    BIO2["BIO-N2: Matriz hidrogel EPS M(t)"]
    BIO3["BIO-N3/N4: Persistencia colectiva"]
    BIO0 --> BIO1 --> BIO2 --> BIO3
  end

  subgraph DIC["Cadena DIC · Dictyostelium discoideum (IDEA-013)"]
    DIC0["DIC-N0: Amebas solitarias"]
    DIC1["DIC-N1: Relevo cooperativo cAMP"]
    DIC2["DIC-N2/N3: Agregación Keller–Segel"]
    DIC4["DIC-N4: Cuerpo fructífero y esporas"]
    DIC0 --> DIC1 --> DIC2 --> DIC4
  end

  HYD2 -- "C_min^germ (θ > 0.22)" --> FOR0
  HYD1 -- "Tensión superficial γ(T)" --> FOR1
  FOR4 -- "Reciclaje húmedo" --> HYD5
  FOR3 -- "Sombreado (-60% E_soil)" --> HYD2

  HYD2 -- "C_min^hyd (θ > 0.16, difusión AHL)" --> BIO1
  HYD1 -- "Medio acuoso difusivo" --> BIO0
  BIO2 -- "Retención hídrica hidrogel" --> HYD2

  HYD2 -- "C_min^hyd (θ > 0.16, difusión cAMP)" --> DIC1
  BIO0 -- "C_min^starv (presa < 0.25)" --> DIC0
```

## Registro de Cadenas y Enlaces Cruzados

| ID Cadena | Documento Wiki | Experimento acoplado | Cruces $C_{\min}$ entrantes | Retroalimentación / salida | Estatus |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **HYD (`N0`–`N6`)** | [`hidratacion_global.md`](hidratacion_global/hidratacion_global.md) | [`exp09_hydration_multiscale_chain.py`](../experiments/physics_batch/exp09_hydration_multiscale_chain.py) | Forzamiento solar (`HYD-N5`), sombreado (`FOR-N3`), reciclaje (`FOR-N4`), hidrogel (`BIO-N2`) | Agua líquida (`HYD-N1`), humedad $\theta(t)$ (`HYD-N2`), lluvia (`HYD-N5`) | `PASS` |
| **FOR (`N0`–`N4`)** | [`bosque_ciclo_hidrologico.md`](bosque_ciclo_hidrologico/bosque_ciclo_hidrologico.md) | [`exp12_photosynthesis_forest_tipping.py`](../experiments/physics_batch/exp12_photosynthesis_forest_tipping.py) | `HYD-N2` ($\theta > 0.22$), `HYD-N1` (cohesión–tensión) | `FOR-N4` $\to$ `HYD-N4/N5` (reciclaje), `FOR-N3` $\to$ `HYD-N2` (sombreado) | `PASS` |
| **BIO (`N0`–`N4`)** | [`biofilm_quorum_sensing.md`](biofilm_quorum_sensing/biofilm_quorum_sensing.md) | [`exp10_quorum_biofilm_chain.py`](../experiments/physics_batch/exp10_quorum_biofilm_chain.py) | `HYD-N1/N2` ($\theta > 0.16$ difusión AHL) | `BIO-N2` $\to$ `HYD-N2` (retención hídrica EPS), `BIO-N0` $\to$ `DIC-N0` (presa) | `PASS` |
| **DIC (`N0`–`N4`)** | [`dictyostelium_agregacion.md`](dictyostelium_agregacion/dictyostelium_agregacion.md) | [`exp11_dictyostelium_multiscale.py`](../experiments/physics_batch/exp11_dictyostelium_multiscale.py) | `HYD-N2` ($\theta > 0.16$ difusión cAMP) + `BIO-N0` (presa $< 0.25$) | Agregación espacial Keller–Segel y supervivencia en esporas (`DIC-N4`) | `PASS` |

## Trazabilidad Teórica Común

Las cuatro cadenas comparten los mismos mecanismos formales verificados en Lean 4: compuertas $C_{\min}$ ([`exists_min_context`](../formalization/ECIT/Triad.lean#L94), `T5`), finitud y subsunción ([`chain_length_bound`](../formalization/ECIT/ICEChains.lean#L31), [`subsumption_chain_preserves_R`](../formalization/ECIT/ICEChains.lean#L47), `T29–T30`), dinámica adaptativa AAS ([`aas_logistic_equilibria`](../formalization/ECIT/SecondaryAxioms.lean#L52), [`aas_upper_boundary_invariant`](../formalization/ECIT/SecondaryAxioms.lean#L88), `T37`) y sinergia informacional AIC ([`aic_lower_bound_log2_three`](../formalization/ECIT/InformationalConsistency.lean#L88), `T39`).

## Próximos Cruces Planificados en la Wiki ICE

- **AST (`IDEA-016`) — Macro-Hub Astronómico Sol–Tierra–Luna:** insolación y zona habitable (`AST-N0` $\to$ `HYD-N1`), rotación 24 h / ciclo día–noche (`AST-N1` $\to$ `HYD-N5`, `FOR-N1`), traslación y oblicuidad $23.44^\circ$ / estaciones (`AST-N2` $\to$ `HYD-N3/N5`, `FOR-N3`) y órbita lunar / mareas $M_2/S_2$ (`AST-N3` $\to$ `HYD-N2`, zonas intermareales `BIO`).
- **IMM (`IDEA-015`):** Inmuno-epidemiología acoplada hospedador $\leftrightarrow$ población.
