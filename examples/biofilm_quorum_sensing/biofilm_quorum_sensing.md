---
title: "Cadena ICE Quorum Sensing y Biofilmes (BIO-N0..N4) ↔ Película Hídrica (HYD-N1/N2)"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Cadena ICE *Quorum Sensing* y Biofilmes (`BIO-N0`–`BIO-N4`) ↔ Película Hídrica (`HYD-N1/N2`)

**Caso Wiki ICE acoplado (`IDEA-012` ↔ `IDEA-011`)**  
**Índice de la red:** [`ICE_WIKI_GRAPH.md`](../ICE_WIKI_GRAPH.md) · **Cadena acoplada:** [`hidratacion_global.md`](../hidratacion_global/hidratacion_global.md) · **Validación numérica:** [`exp10_quorum_biofilm_chain.py`](../../experiments/physics_batch/exp10_quorum_biofilm_chain.py)

## 1. Arquitectura de Eslabones y Cruces Wiki

| Nodo | Escala | Invariancia $`I_n`$ | $`C_{\min}`$ interno y **cruce Wiki entrante** | Emergencia $`E_n`$ y **retorno saliente** |
| :--- | :--- | :--- | :--- | :--- |
| **BIO-N0 · Célula / AHL** | $10^{-6}\,\text{m}$ | Biomasa bacteriana $B(t)$ y secreción basal de autoinductor | **Desde [`HYD-N1`](../hidratacion_global/hidratacion_global.md):** medio acuoso líquido para metabolismo y transporte | Crecimiento logístico AAS $K(\theta)$ y flujo basal de señal AHL |
| **BIO-N1 · *Quorum Sensing*** | $10^{-5}\text{–}10^{-4}\,\text{m}$ | Señal colectiva $A(t)$ (bucle LuxI/LuxR, Hill $n=4$) | **Desde [`HYD-N2`](../hidratacion_global/hidratacion_global.md):** $`\theta > C_{\min}^{\text{hyd}} = 0.16`$ + densidad $`A > C_{\min}^{\text{QS}} = 0.35`$ | Transición cooperativa de encendido colectivo $H(A) \to 1$ |
| **BIO-N2 · Matriz EPS** | $10^{-4}\text{–}10^{-3}\,\text{m}$ | Polímero extracelular hidratado $M(t) \in [0, 1]$ | Interruptor `BIO-N1` activo ($H(A) > 0$) | Hidrogel viscoelástico $\to$ **reduce evaporación local en [`HYD-N2`](../hidratacion_global/hidratacion_global.md)** |
| **BIO-N3/N4 · Biofilm Maduro** | $10^{-3}\text{–}10^{-2}\,\text{m}$ | Colonia protegida frente a antibióticos y desecación | Matriz $M(t)$ sobre umbral de blindaje | Persistencia colectiva bajo pulsos de estrés y preservación del microentorno hídrico |

## 2. Validación Numérica y Pruebas de Falsación (`exp10_quorum_biofilm_chain.py`)

El experimento somete la colonia a 4 pulsos periódicos de **antibiótico + desecación ambiental** ($`\theta_{\text{env}} = 0.13 < C_{\min}^{\text{hyd}}`$ durante 24 h cada ciclo) comparando la cadena acoplada frente a un control ablado planctónico (sin *quorum sensing* ni EPS) y un control seco ($`\theta_{\text{env}} = 0.14 \le 0.16`$).

Resultado en modo completo (`360 h`, `0.98 s`) y `--fast` (`240 h`, `0.84 s`): **`PASS`**.

1. **Ablación de `BIO-N1/N2` (QS + matriz EPS):**
   - Biofilm acoplado: $`B_{\text{acoplado}} = 0.4399`$, matriz $M = 0.4611$.
   - Control planctónico ablado: $`B_{\text{ablado}} = 0.0226`$.
   - Ventaja neta de persistencia: **$\Delta B = 0.4173$** (umbral de falsación $> 0.35$; en `--fast`: $\Delta B = 0.456$).
2. **Compuerta hídrica entrante `HYD-N2 → BIO-N1` ($`C_{\min}^{\text{hyd}} = 0.16`$):**
   - En el control seco ($\theta = 0.14 \le 0.16$), la difusión de AHL se apaga y la matriz EPS permanece estrictamente en **$`M_{\text{dry}} = 0.0000`$** (umbral $< 0.05$).
3. **Retorno estabilizador del hidrogel `BIO-N2 → HYD-N2`:**
   - Durante los pulsos secos ($`\theta_{\text{env}} = 0.13`$), el hidrogel EPS mantiene la humedad mínima local en **$`\theta_{\min} = 0.1622 > 0.16`$** (por encima de $`C_{\min}^{\text{hyd}}`$), mientras que el control sin EPS cae a **$`\theta_{\min} = 0.1366 < 0.16`$**.
4. **Transición cooperativa de quórum y sinergia AIC (`T39`):**
   - Al barrer la capacidad de carga $K \in [0.10, 1.15]$, aparece un salto cooperativo nítido de **$`\Delta M^* = 0.8176`$** (umbral $> 0.40$).
   - Sobre la tríada $(B, A, M)$ se midió **$`\mathfrak{I}_{\text{ICE}} = 2.3081\,\text{bits} \ge \log_2 3 \approx 1.585\,\text{bits}`$**.

![Cruce Wiki ICE Biofilm Quorum Sensing y Pelicula Hidrica](../../outlet/physics_batch/figures/exp10_quorum_biofilm_chain.png)

## 3. Trazabilidad Formal en Lean 4

| Mecanismo en la cadena | Teorema verificado en Lean 4 |
| :--- | :--- |
| Compuerta mínima hídrica y de quórum $`C_{\min}^{\text{hyd}}, C_{\min}^{\text{QS}}`$ | [`exists_min_context`](../../formalization/ECIT/Triad.lean#L94) (`T5`) |
| Dinámica logística adaptativa de $B(t)$ hacia $K(\theta)$ (`BIO-N0`) | [`aas_logistic_equilibria`](../../formalization/ECIT/SecondaryAxioms.lean#L52), [`aas_logistic_positive_interior`](../../formalization/ECIT/SecondaryAxioms.lean#L71), [`aas_logistic_restoring_above_K`](../../formalization/ECIT/SecondaryAxioms.lean#L79), [`aas_upper_boundary_invariant`](../../formalization/ECIT/SecondaryAxioms.lean#L88) (`T37a–T37d`) |
| Invariancia de escala y positividad sinérgica de $`\mathfrak{I}_{\text{ICE}}`$ | [`aic_scale_invariant`](../../formalization/ECIT/InformationalConsistency.lean#L63), [`aic_lower_bound_log2_three`](../../formalization/ECIT/InformationalConsistency.lean#L88), [`aic_scalar_strictly_positive`](../../formalization/ECIT/InformationalConsistency.lean#L104) (`T39b–T39d`) |
