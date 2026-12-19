---
title: "Wiki ICE — Grafo de Cadenas Acopladas Multi-Escala"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Wiki ICE — Grafo de Cadenas Acopladas Multi-Escala

En lugar de estudiar sistemas complejos como cadenas verticales aisladas, la **Wiki ICE** organiza las cadenas verificadas de ECIT como un **grafo relacional vivo**, donde los invariantes emergentes de una cadena ingresan explícitamente como **contexto mínimo habilitador ($C_{\min}$)** de otra cadena y las emergencias macroscópicas cierran **bucles de retroalimentación entre escalas**.

## Mapa de Cruces Activos

```mermaid
flowchart LR
  subgraph HYD["Cadena HYD · Hidratación Global (IDEA-011)"]
    HYD1["HYD-N1: Agua líquida y γ(T)"]
    HYD2["HYD-N2: Humedad del suelo θ(t) y xilema"]
    HYD4["HYD-N4: Vapor atmosférico y nubes"]
    HYD5["HYD-N5: Precipitación y clima regional"]
    HYD1 --> HYD2 --> HYD4 --> HYD5
  end

  subgraph FOR["Cadena FOR · Semilla–Bosque–Clima (IDEA-014)"]
    FOR0["FOR-N0: Germinación de semilla (C_min^germ)"]
    FOR1["FOR-N1/N2: Fotosíntesis y conductancia hidráulica"]
    FOR3["FOR-N3: Dosel forestal F(t) (AAS K(C))"]
    FOR4["FOR-N4: Evapotranspiración y reciclaje húmedo"]
    FOR0 --> FOR1 --> FOR3 --> FOR4
  end

  HYD2 -- "C_min^germ (θ > 0.22)" --> FOR0
  HYD1 -- "Tensión superficial γ(T)" --> FOR1
  FOR4 -- "Reciclaje atmosférico (+κ·P_ext·F)" --> HYD5
  FOR3 -- "Sombreado de suelo (-60% E_soil)" --> HYD2
```

## Registro de Cadenas y Enlaces Cruzados

| ID Cadena | Documento Wiki | Experimento acoplado | Cruces $C_{\min}$ entrantes | Retroalimentación saliente | Estatus |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **HYD (`N0`–`N6`)** | [`hidratacion_global.md`](hidratacion_global/hidratacion_global.md) | [`exp09_hydration_multiscale_chain.py`](../experiments/physics_batch/exp09_hydration_multiscale_chain.py) | Forzamiento solar/rotacional (`HYD-N5`), sombreado (`FOR-N3`), reciclaje húmedo (`FOR-N4`) | Humedad del suelo $\theta(t)$ (`HYD-N2`), tensión superficial $\gamma(T)$ (`HYD-N1`), lluvia (`HYD-N5`) | `PASS` |
| **FOR (`N0`–`N4`)** | [`bosque_ciclo_hidrologico.md`](bosque_ciclo_hidrologico/bosque_ciclo_hidrologico.md) | [`exp12_photosynthesis_forest_tipping.py`](../experiments/physics_batch/exp12_photosynthesis_forest_tipping.py) | `HYD-N2` ($\theta > C_{\min}^{\text{germ}} = 0.22$), `HYD-N1` (agua líquida / xilema) | `FOR-N4` $\to$ `HYD-N4/N5` (reciclaje de precipitación), `FOR-N3` $\to$ `HYD-N2` (retención de humedad) | `PASS` |

## Significado Teórico del Bucle Cruzado

Mientras una cadena vertical acíclica está acotada en longitud por [`chain_length_bound`](../formalization/ECIT/ICEChains.lean#L31) (`T29`) y conserva el orden de tensión bajo subsunción ([`subsumption_chain_preserves_R`](../formalization/ECIT/ICEChains.lean#L47), `T30`), el cruce **HYD $\leftrightarrow$ FOR** cierra un **bucle de persistencia mutua entre niveles distintos**:

- **Nivel bajo (`HYD-N2` $\to$ `FOR-N0`):** sin agua sobre el umbral mínimo $C_{\min}^{\text{germ}}$ ([`exists_min_context`](../formalization/ECIT/Triad.lean#L94), `T5`), la germinación se apaga estrictamente ($G(\theta) = 0$).
- **Nivel intermedio (`FOR-N3`):** la cobertura forestal evoluciona bajo la dinámica logística adaptativa del Axioma 6 con capacidad contextual $K(\theta)$ ([`aas_logistic_equilibria`](../formalization/ECIT/SecondaryAxioms.lean#L52), [`aas_upper_boundary_invariant`](../formalization/ECIT/SecondaryAxioms.lean#L88), `T37`).
- **Nivel macro (`FOR-N4` $\to$ `HYD-N5`):** el reciclaje atmosférico sostiene la precipitación regional y genera **biestabilidad bosque $\leftrightarrow$ sabana con histéresis**, cumpliendo la cota de sinergia informacional $\mathfrak{I}_{\text{ICE}} \ge \log_2 3$ ([`aic_lower_bound_log2_three`](../formalization/ECIT/InformationalConsistency.lean#L88), `T39`).

## Próximos Cruces Planificados en la Wiki ICE

- **BIO (`IDEA-012`):** *Quorum sensing* y biofilmes bacterianos (cruce con `HYD-N1/N2` como medio acuoso difusivo).
- **DIC (`IDEA-013`):** Agregación multicelular en *Dictyostelium discoideum* (cruce con escasez de nutrientes como umbral $C_{\min}$).
- **IMM (`IDEA-015`):** Inmuno-epidemiología acoplada hospedador $\leftrightarrow$ población.
