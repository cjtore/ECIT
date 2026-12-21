---
title: "Cadena ICE Bosque–Clima (FOR-N0..N4) ↔ Ciclo del Agua (HYD-N1..N5)"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Cadena ICE Bosque–Clima (`FOR-N0`–`FOR-N4`) ↔ Ciclo del Agua (`HYD-N1`–`HYD-N5`)

**Caso Wiki ICE acoplado (`IDEA-014` ↔ `IDEA-011`)**  
**Índice de la red:** [`ICE_WIKI_GRAPH.md`](../ICE_WIKI_GRAPH.md) · **Cadena acoplada:** [`hidratacion_global.md`](../hidratacion_global/hidratacion_global.md) · **Validación numérica:** [`exp12_photosynthesis_forest_tipping.py`](../../experiments/physics_batch/exp12_photosynthesis_forest_tipping.py)

## 1. Arquitectura de Eslabones y Cruces Wiki

| Nodo | Escala | Invariancia $`I_n`$ | $`C_{\min}`$ interno y **cruce Wiki entrante** | Emergencia $`E_n`$ y **retorno saliente** |
| :--- | :--- | :--- | :--- | :--- |
| **FOR-N0 · Semilla** | $10^{-3}\text{–}10^{-2}\,\text{m}$ | Banco de semillas viable | **Desde [`HYD-N2`](../hidratacion_global/hidratacion_global.md):** $`\theta > C_{\min}^{\text{germ}} = 0.22\,\text{m}^3/\text{m}^3`$ | Activación germinativa $G(\theta) > 0$ (estrictamente $0$ si $\theta \le 0.22$) |
| **FOR-N1/N2 · Hoja y Xilema** | $10^{-5}\text{–}10^{1}\,\text{m}$ | Conductancia estomática y fotosíntesis | **Desde [`HYD-N1/N2`](../hidratacion_global/hidratacion_global.md):** $`\theta > \theta_{\text{wilt}} = 0.14`$ y cohesión–tensión $\gamma(T)$ | Capacidad de carga contextual $K(\theta)$ (Axioma 6 AAS) |
| **FOR-N3 · Dosel Forestal** | $10^{1}\text{–}10^{4}\,\text{m}$ | Cobertura forestal $F(t) \in [0, 1]$ | Balance AAS + reclutamiento `FOR-N0` frente a percolación de fuego en sabana | Microclima sombreado $\to$ **reduce evaporación de suelo en [`HYD-N2`](../hidratacion_global/hidratacion_global.md)** |
| **FOR-N4 · Bomba Biótica** | $10^{4}\text{–}10^{6}\,\text{m}$ | Flujo de evapotranspiración y reciclaje húmedo | Dosel cerrado $F(t)$ + conductancia $`f_{\text{hyd}}(\theta)`$ | Precipitación reciclada $`P_{\text{rec}}`$ $\to$ **retroalimenta [`HYD-N4/N5`](../hidratacion_global/hidratacion_global.md)** |

## 2. Validación Numérica y Pruebas de Falsación (`exp12_photosynthesis_forest_tipping.py`)

El modelo acopla la dinámica de cobertura forestal (Axioma 6 AAS con capacidad de carga $K(\theta)$ + reclutamiento germinativo compuertado por $`C_{\min}^{\text{germ}}`$ + mortalidad por percolación de fuego tipo Staver–Archibald–Levin) con el balance hídrico de la zona radicular en régimen de transición tropical bosque–sabana ($`P_{\text{ext}} = 3.85\,\text{mm/día} \approx 1405\,\text{mm/año}`$, semilla `42`).

Resultado en modo completo (`3650 días`, `1.28 s`) y `--fast` (`2555 días`, `1.09 s`): **`PASS`**.

1. **Ablación del cruce `FOR-N4 → HYD-N5` y sombreado `FOR-N3 → HYD-N2`:**
   - Sistema acoplado: $`F_{\text{acoplado}} = 0.6909`$, humedad media $\theta = 0.3389\,\text{m}^3/\text{m}^3$.
   - Sistema ablado (sin retorno al ciclo del agua): $`F_{\text{ablado}} = 0.0786`$, humedad media $\theta = 0.2311\,\text{m}^3/\text{m}^3$.
   - Caída neta de persistencia: **$\Delta F = 0.6123$** (supera holgadamente el umbral de falsación $> 0.30$).
2. **Biestabilidad e histéresis bosque $\leftrightarrow$ sabana:**
   - Al barrer $`P_{\text{ext}}`$ de $5.4$ a $2.2\,\text{mm/día}$ y regresar, aparece una brecha máxima de histéresis **$`\Delta F_{\text{hyst}} = 0.4001`$** (umbral $> 0.25$) en torno a $`P_{\text{ext}} \approx 3.71\text{–}3.89\,\text{mm/día}`$.
3. **Violación de $`C_{\min}^{\text{germ}}`$ por sequía transitoria (3 años a $1.40\,\text{mm/día}$):**
   - Durante los **`1126 días`** con $\theta \le 0.22$, la activación de semillas se apagó estrictamente (**$`G_{\max} = 0.0`$**) y la cobertura cayó hacia el estado degradado ($`F_{\text{post}} = 0.2471`$).
4. **Consistencia Informacional empírica (Axioma 8 · AIC, `T39`):**
   - Sobre la tríada acoplada $`(F, \theta, P_{\text{rec}})`$ se midió **$`\mathfrak{I}_{\text{ICE}} = 4.1453\,\text{bits} \ge \log_2 3 \approx 1.585\,\text{bits}`$**.

![Cruce Wiki ICE Bosque-Clima y Ciclo del Agua](../../outlet/physics_batch/figures/exp12_photosynthesis_forest_tipping.png)

## 3. Trazabilidad Formal en Lean 4

| Mecanismo en la cadena | Teorema verificado en Lean 4 |
| :--- | :--- |
| Umbral mínimo habilitador $`C_{\min}^{\text{germ}}`$ (`HYD-N2 → FOR-N0`) | [`exists_min_context`](../../formalization/ECIT/Triad.lean#L94) (`T5`) |
| Equilibrios y estabilidad logística de $F(t)$ hacia $K(\theta)$ (`FOR-N3`) | [`aas_logistic_equilibria`](../../formalization/ECIT/SecondaryAxioms.lean#L52), [`aas_logistic_positive_interior`](../../formalization/ECIT/SecondaryAxioms.lean#L71), [`aas_logistic_restoring_above_K`](../../formalization/ECIT/SecondaryAxioms.lean#L79), [`aas_upper_boundary_invariant`](../../formalization/ECIT/SecondaryAxioms.lean#L88) (`T37a–T37d`) |
| Invariancia de escala y positividad sinérgica de $`\mathfrak{I}_{\text{ICE}}`$ | [`aic_scale_invariant`](../../formalization/ECIT/InformationalConsistency.lean#L63), [`aic_lower_bound_log2_three`](../../formalization/ECIT/InformationalConsistency.lean#L88), [`aic_scalar_strictly_positive`](../../formalization/ECIT/InformationalConsistency.lean#L104) (`T39b–T39d`) |
