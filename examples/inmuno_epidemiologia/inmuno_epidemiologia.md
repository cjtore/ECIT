---
title: "Cadena IMM — Inmuno-Epidemiología Multi-Escala (BIO-N0 → IMM-N0..N2)"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Cadena `IMM` — Inmuno-Epidemiología Multi-Escala (`Hospedador ↔ Población`)

**Puente Biológico–Poblacional Wiki ICE (`IDEA-015`: `BIO-N0` → `IMM-N0` → `IMM-N1` ↔ `IMM-N2`)**  
**Índice de la red:** [`ICE_WIKI_GRAPH.md`](../ICE_WIKI_GRAPH.md) · **Contrato KB auditado:** [`knowledge/wiki_ice_graph.json`](../../knowledge/wiki_ice_graph.json) · **Validación numérica:** [`exp13_immuno_epidemiology_chain.py`](../../experiments/exp13_immuno_epidemiology_chain.py)

> **Calibración epistémica:** Los teoremas formales citados abajo están verificados en Lean 4 sobre las estructuras abstractas de ECIT (`RelationalTime.lean`, `SecondaryAxioms.lean`, `ICEChains.lean`). La biestabilidad e histéresis multi-escala reportadas aquí corresponden a un **experimento numérico calibrado** sobre un sistema EDO acoplado de 5 variables con ablación negativa explícita.

## 1. Arquitectura de la Cadena `IMM` y Activación de Lentes ECIT

| Nodo | Escala / tiempo | Mecanismo acoplado | Lentes ECIT activos | Cruce Wiki ICE |
| :--- | :--- | :--- | :--- | :--- |
| **IMM-N0 · Dinámica Viral e Inmunidad Innata** | $10\,\mu\text{m}$ / $3\,\text{h}$ | Replicación viral logística AAS frente a aclaramiento inmune saturante; en aislamiento ($I=0$) el hospedador aclara incluso viremia alta ($`V(10\,\text{d}) = 0.00409`$) | Ninguno (escala rápida única bien mezclada) | Recibe carga patógena de [`BIO-N0`](../biofilm_quorum_sensing/biofilm_quorum_sensing.md) y `PRIM:CELL_MEMBRANE_METABOLISM` |
| **IMM-N1 · Escape Inmune y Excreción $\beta(V)$** | $1\,\text{mm}$ / $1\,\text{d}$ | Excreción cooperativa de Hill $`f(V) = \varepsilon + (1-\varepsilon) V^3/(V_{50}^3 + V^3)`$ acoplada a re-exposición ambiental $`\phi_{\text{env}} I(t)`$ | **FEC** (campo de inóculo mucosal/aerosol) + **$\tau$** (`stiffness_ratio = 1440.0`) | Activa `PRIM:FICK_DIFFUSION_AQUEOUS` y retroalimentación `IMM-N2 → IMM-N1` |
| **IMM-N2 · Onda Epidémica SIRS e Histéresis** | $10\,\text{km}$ / $180\,\text{d}$ | Dinámica poblacional SIRS con conservación exacta $S+I+R=1$ y pérdida de inmunidad en 6 meses ($\omega = 1/180\,\text{d}^{-1}$) | **FEC** (fuerza de infección $`\lambda = \beta(V) I`$) + **$\tau$** (`stiffness_ratio = 1440.0`) | Histéresis emergente ausente en ambos subsistemas aislados |

## 2. Validación Numérica y Ablación Negativa (`exp13_immuno_epidemiology_chain.py`)

La integración rígida con Jacobiano analítico (`Radau` y validación cruzada `BDF`, semilla fija `seed = 42`) supera todos los criterios cuantitativos tanto en modo `--fast` (`2.88 s`) como en modo completo (`4.21 s`): **`PASS`**.

1. **No-circularidad (ausencia de biestabilidad aislada):**
   - Hospedador aislado ($I = 0$) partiendo de viremia alta ($V_0 = 6.0$): aclara completamente a **$`V_{\text{final}} = 0.00409`$**.
   - Población SIRS desacoplada ($`\beta_{\text{const}} = 0.50\,\beta_0`$): exhibe una bifurcación transcrítica suave y reversible sin histéresis (**$`\Delta I_{\text{ablación}} = 2 \times 10^{-6}`$**).
2. **Rigidez multi-escala y Lente de Tiempo Relacional $\tau(t)$:**
   - Razón de escalas temporales: $`\tau_{\text{slow}} / \tau_{\text{fast}} = 180\,\text{d} / 3\,\text{h} = 1440.0 \ge 100`$.
   - Razón de valores propios del Jacobiano reducido 4D en el atractor endémico: **`116.52 ≥ 100`**.
   - Tasa mínima de tiempo relacional durante el transiente de escape viral: **$`(d\tau/dt)_{\min} = 0.3857`$** (con monotonicidad estricta `T1` y cota $`0 \le \tau(t) \le t`$ `T2`, acumulando un desfase relacional de `6.286 d`).
3. **Tipping e histéresis multi-escala frente a ablación:**
   - Sistema acoplado $\beta(V)$ bajo pulso de inóculo de 7 días ($\beta_0 = 0.70$): dispara una onda epidémica ($`I_{\text{pico}} = 0.6603`$) y fija el atractor endémico ($`I^* = 0.0638`$, $`V^* = 4.603`$).
   - Barrido cuasi-estático ida/vuelta en $\beta_0 \in [0.05, 1.30]$: histéresis acoplada **$`\Delta I_{\max} = 0.0655`$** ($`\Delta V_{\max} = 4.665`$) frente a **$`\Delta I_{\text{ablación}} = 2 \times 10^{-6}`$** al desacoplar $\beta(V)$.
4. **Conservación numérica y convergencia de integradores:**
   - Error máximo de conservación poblacional $`\max_t |S(t)+I(t)+R(t)-1| = 3.37 \times 10^{-12}`$.
   - Discrepancia máxima `Radau` vs. `BDF` en norma $`L_\infty`$: $`5.18 \times 10^{-6}`$.

![Cadena IMM Inmuno-Epidemiologia Multi-Escala](../../experiments/exp13_immuno_epidemiology_chain.png)

## 3. Trazabilidad Formal en Lean 4

| Mecanismo en la Cadena `IMM` | Teorema verificado en Lean 4 |
| :--- | :--- |
| Positividad, monotonicidad y cota del tiempo relacional $\tau(t)$ | [`timeRate_pos`](../../formalization/ECIT/RelationalTime.lean#L42), [`relationalTime_strictMono`](../../formalization/ECIT/RelationalTime.lean#L80), [`relationalTime_bounds`](../../formalization/ECIT/RelationalTime.lean#L99) (`T1–T2`) |
| Dinámica logística adaptativa AAS e invarianza superior | [`aas_logistic_equilibria`](../../formalization/ECIT/SecondaryAxioms.lean#L52), [`aas_upper_boundary_invariant`](../../formalization/ECIT/SecondaryAxioms.lean#L88) (`T37`) |
| Subsunción jerárquica `BIO-N0 → IMM-N0..N2` | [`subsumption_chain_preserves_R`](../../formalization/ECIT/ICEChains.lean#L47) (`T30`) |
