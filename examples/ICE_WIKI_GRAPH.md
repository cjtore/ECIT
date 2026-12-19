---
title: "Wiki ICE — Grafo de Cadenas Acopladas Multi-Escala"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Wiki ICE — Grafo de Cadenas Acopladas Multi-Escala

En lugar de estudiar sistemas complejos como cadenas verticales aisladas, la **Wiki ICE** organiza las cadenas verificadas de ECIT como un **grafo relacional vivo**, donde los invariantes emergentes de una cadena ingresan explícitamente como **contexto mínimo habilitador ($C_{\min}$)** de otras cadenas y las emergencias macroscópicas cierran **bucles de retroalimentación entre escalas**.

Actualmente el nodo **`HYD-N1/N2`** (agua líquida y humedad de película/suelo de Hidratación Global) actúa como **hub transversal** que habilita simultáneamente dos cadenas biológicas separadas por más de siete órdenes de magnitud espaciales: **Biofilmes bacterianos (`BIO`, $10^{-6}\text{–}10^{-3}\,\text{m}$)** y **Bosque–Clima (`FOR`, $10^{-3}\text{–}10^{6}\,\text{m}$)**.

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
    BIO0["BIO-N0: Metabolismo celular y AHL"]
    BIO1["BIO-N1: Interruptor Quorum (C_min^QS)"]
    BIO2["BIO-N2: Matriz hidrogel EPS M(t)"]
    BIO3["BIO-N3/N4: Persistencia colectiva"]
    BIO0 --> BIO1 --> BIO2 --> BIO3
  end

  HYD2 -- "C_min^germ (θ > 0.22)" --> FOR0
  HYD1 -- "Tensión superficial γ(T)" --> FOR1
  FOR4 -- "Reciclaje húmedo (+κ·P_ext·F)" --> HYD5
  FOR3 -- "Sombreado (-60% E_soil)" --> HYD2

  HYD2 -- "C_min^hyd (θ > 0.16, difusión AHL)" --> BIO1
  HYD1 -- "Medio acuoso difusivo" --> BIO0
  BIO2 -- "Retención hídrica hidrogel (-72% evap)" --> HYD2
```

## Registro de Cadenas y Enlaces Cruzados

| ID Cadena | Documento Wiki | Experimento acoplado | Cruces $C_{\min}$ entrantes | Retroalimentación saliente | Estatus |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **HYD (`N0`–`N6`)** | [`hidratacion_global.md`](hidratacion_global/hidratacion_global.md) | [`exp09_hydration_multiscale_chain.py`](../experiments/physics_batch/exp09_hydration_multiscale_chain.py) | Forzamiento solar (`HYD-N5`), sombreado (`FOR-N3`), reciclaje (`FOR-N4`), retención EPS (`BIO-N2`) | Agua líquida (`HYD-N1`), humedad $\theta(t)$ (`HYD-N2`), lluvia (`HYD-N5`) | `PASS` |
| **FOR (`N0`–`N4`)** | [`bosque_ciclo_hidrologico.md`](bosque_ciclo_hidrologico/bosque_ciclo_hidrologico.md) | [`exp12_photosynthesis_forest_tipping.py`](../experiments/physics_batch/exp12_photosynthesis_forest_tipping.py) | `HYD-N2` ($\theta > C_{\min}^{\text{germ}} = 0.22$), `HYD-N1` (cohesión–tensión) | `FOR-N4` $\to$ `HYD-N4/N5` (reciclaje lluvia), `FOR-N3` $\to$ `HYD-N2` (sombreado) | `PASS` |
| **BIO (`N0`–`N4`)** | [`biofilm_quorum_sensing.md`](biofilm_quorum_sensing/biofilm_quorum_sensing.md) | [`exp10_quorum_biofilm_chain.py`](../experiments/physics_batch/exp10_quorum_biofilm_chain.py) | `HYD-N1/N2` ($\theta > C_{\min}^{\text{hyd}} = 0.16$ para difusión AHL) | `BIO-N2` $\to$ `HYD-N2` (hidrogel EPS retiene película húmeda sobre $C_{\min}^{\text{hyd}}$) | `PASS` |

## Significado Teórico de los Bucles Cruzados

Mientras una cadena vertical acíclica está acotada en longitud por [`chain_length_bound`](../formalization/ECIT/ICEChains.lean#L31) (`T29`) y conserva el orden de tensión bajo subsunción ([`subsumption_chain_preserves_R`](../formalization/ECIT/ICEChains.lean#L47), `T30`), tanto **HYD $\leftrightarrow$ FOR** como **HYD $\leftrightarrow$ BIO** exhiben el mismo patrón universal en escalas radicalmente distintas:

1. **Compuerta de entrada $C_{\min}$ ([`exists_min_context`](../formalization/ECIT/Triad.lean#L94), `T5`):** si el nodo hídrico `HYD-N2` cae por debajo del umbral ($\theta \le 0.22$ en semillas; $\theta \le 0.16$ en difusión AHL), la transición biológica se apaga estrictamente ($0.0$).
2. **Dinámica adaptativa AAS ([`aas_logistic_equilibria`](../formalization/ECIT/SecondaryAxioms.lean#L52), [`aas_upper_boundary_invariant`](../formalization/ECIT/SecondaryAxioms.lean#L88), `T37`):** la biomasa/cobertura evoluciona hacia una capacidad de carga $K(\theta)$ modulada por el contexto hídrico.
3. **Retorno estabilizador y sinergia AIC ([`aic_lower_bound_log2_three`](../formalization/ECIT/InformationalConsistency.lean#L88), `T39`):** la estructura emergente (dosel forestal o hidrogel EPS) protege activamente el propio contexto hídrico `HYD-N2` que necesita para persistir, satisfaciendo $\mathfrak{I}_{\text{ICE}} \ge \log_2 3$.

## Próximos Cruces Planificados en la Wiki ICE

- **DIC (`IDEA-013`):** Agregación multicelular en *Dictyostelium discoideum* (escasez de nutrientes como disparo $C_{\min}$).
- **IMM (`IDEA-015`):** Inmuno-epidemiología acoplada hospedador $\leftrightarrow$ población.
