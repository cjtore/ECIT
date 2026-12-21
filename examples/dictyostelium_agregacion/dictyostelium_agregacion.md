---
title: "Cadena ICE Dictyostelium discoideum (DIC-N0..N4) ↔ Agua (HYD-N2) y Presa (BIO-N0)"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Cadena ICE *Dictyostelium discoideum* (`DIC-N0`–`DIC-N4`) ↔ Película Hídrica (`HYD-N2`) y Presa Bacteriana (`BIO-N0`)

**Caso Wiki ICE doblemente acoplado (`IDEA-013` ↔ `IDEA-011` + `IDEA-012`)**  
**Índice de la red:** [`ICE_WIKI_GRAPH.md`](../ICE_WIKI_GRAPH.md) · **Cadenas acopladas:** [`hidratacion_global.md`](../hidratacion_global/hidratacion_global.md), [`biofilm_quorum_sensing.md`](../biofilm_quorum_sensing/biofilm_quorum_sensing.md) · **Validación numérica:** [`exp11_dictyostelium_multiscale.py`](../../experiments/physics_batch/exp11_dictyostelium_multiscale.py)

## 1. Arquitectura de Eslabones y Doble Cruce Wiki

| Nodo | Escala | Invariancia $`I_n`$ | $`C_{\min}`$ interno y **cruces Wiki entrantes** | Emergencia $`E_n`$ |
| :--- | :--- | :--- | :--- | :--- |
| **DIC-N0 · Ameba solitaria** | $10^{-5}\,\text{m}$ | Población vegetativa uniforme $\rho(x, t)$ | **Desde [`BIO-N0`](../biofilm_quorum_sensing/biofilm_quorum_sensing.md):** agotamiento de presa bacteriana $`< C_{\min}^{\text{starv}} = 0.25`$ | Cambio de fase metabólica a estado excitable |
| **DIC-N1 · Señal cAMP** | $10^{-4}\text{–}10^{-3}\,\text{m}$ | Campo extracelular $c(x, t)$ con relevo cooperativo | **Desde [`HYD-N2`](../hidratacion_global/hidratacion_global.md):** película líquida $`\theta > C_{\min}^{\text{hyd}} = 0.16`$ | Gradientes difusivos $\nabla c$ que coordinan el colectivo |
| **DIC-N2/N3 · Agregación** | $10^{-3}\text{–}10^{-2}\,\text{m}$ | Flujo quimiotáctico Keller–Segel con saturación de volumen | Movilidad $\chi(\theta) > 0$ + estado de inanición | Ruptura de simetría espacial en montículos densos ($\rho \ge 1.8$) |
| **DIC-N4 · Esporulación** | $10^{-2}\,\text{m}$ | Cuerpo fructífero y esporas latentes | Masa celular dentro de agregados densos | Supervivencia colectiva frente a hambruna prolongada |

## 2. Validación Numérica Espacial (`exp11_dictyostelium_multiscale.py`)

El experimento integra en volúmenes finitos conservativos la EDP 1D periódica de Keller–Segel acoplada a difusión/relevo de cAMP y consumo de presa bacteriana (`64` celdas, `1800` pasos en modo completo, `1.33 s`; `48` celdas, `1600` pasos en `--fast`, `1.42 s`, semilla `42`).

Resultado en ambos modos: **`PASS`**.

1. **Agregación espontánea y ablación de quimiotaxis ($\chi = 0$):**
   - Sistema acoplado: contraste espacial **$\max(\rho)/\langle\rho\rangle = 5.82$**, fracción de masa en esporas **$`S_{\text{acoplado}} = 0.9286`$** (`92.9%`).
   - Control ablado ($\chi = 0$): contraste **$1.04$**, esporas **$`S_{\text{ablado}} = 0.0000`$** (caída neta **$\Delta S = 0.9286$**, umbral $> 0.40$).
2. **Compuerta hídrica `HYD-N2` ($\theta = 0.14 \le 0.16$):**
   - Sin película acuosa difusiva, las amebas no agregan (contraste **$1.04 \le 1.25$**, esporas **$0.0000$**).
3. **Control bien alimentado `BIO-N0` (presa constante $> 0.25$):**
   - Sin cruzar el umbral de inanición, la población permanece solitaria sin esporulación prematura (contraste **$1.04 \le 1.25$**, esporas **$0.0000$**).
4. **Consistencia Informacional empírica (Axioma 8 · AIC, `T39`):**
   - Sobre la tríada $(\text{contraste}, \langle\text{cAMP}\rangle, S)$ se midió **$`\mathfrak{I}_{\text{ICE}} = 2.8620\,\text{bits} \ge \log_2 3 \approx 1.585\,\text{bits}`$**.

![Cruce Wiki ICE Dictyostelium Agua y Presa Bacteriana](../../outlet/physics_batch/figures/exp11_dictyostelium_multiscale.png)

## 3. Trazabilidad Formal en Lean 4

| Mecanismo en la cadena | Teorema verificado en Lean 4 |
| :--- | :--- |
| Doble compuerta mínima $`C_{\min}^{\text{hyd}}`$ (`HYD-N2`) y $`C_{\min}^{\text{starv}}`$ (`BIO-N0`) | [`exists_min_context`](../../formalization/ECIT/Triad.lean#L94) (`T5`) |
| Subsunción y acotación de cadenas jerárquicas | [`chain_length_bound`](../../formalization/ECIT/ICEChains.lean#L31), [`subsumption_chain_preserves_R`](../../formalization/ECIT/ICEChains.lean#L47) (`T29–T30`) |
| Invariancia de escala y sinergia informacional de $`\mathfrak{I}_{\text{ICE}}`$ | [`aic_scale_invariant`](../../formalization/ECIT/InformationalConsistency.lean#L63), [`aic_lower_bound_log2_three`](../../formalization/ECIT/InformationalConsistency.lean#L88), [`aic_scalar_strictly_positive`](../../formalization/ECIT/InformationalConsistency.lean#L104) (`T39b–T39d`) |
