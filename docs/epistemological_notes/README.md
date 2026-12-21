---
title: "Notas Epistemológicas y Fronteras Críticas de ECIT"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Notas Epistemológicas y Fronteras Críticas de ECIT

Esta carpeta está dirigida a lectores con formación en física teórica, matemática aplicada, lógica formal o filosofía de la ciencia. Su propósito es **delimitar con precisión qué afirma y qué no afirma la Teoría de Invariancia Contextual Emergente (ECIT)**, anticipando las objeciones más frecuentes sobre su alcance formal, físico y empírico.

En todo el repositorio rige una regla de separación estricta en tres estratos:

1. **Teorema formal verificado en Lean 4 (`T1–T39`):** implicación deductiva condicional ($H \implies C$) compilada en Lean `v4.14.0` + Mathlib con cero `sorryAx` y cero axiomas propios ([`Audit.lean`](../../formalization/ECIT/Audit.lean#L19)).
2. **Modelo físico o numérico calibrado:** instanciación concreta con unidades, parámetros sin ajuste libre y criterio explícito de falsación (`PASS` / `FALSIFIED` / `ERROR`).
3. **Hipótesis o programa de investigación abierto:** conjeturas interdisciplinarias que requieren validación experimental independiente y no deben leerse como demostradas por la capa formal.

## Índice de Notas Críticas

| # | Documento | Punto delicado que aclara | Referencias Lean 4 |
| :--- | :--- | :--- | :--- |
| 01 | [`01_alcance_formalizacion_lean.md`](01_alcance_formalizacion_lean.md) | Qué prueba (y qué no prueba) la verificación en Lean 4; truncamiento de series infinitas. | `T1–T39`, `T36`, `T38` |
| 02 | [`02_termodinamica_extendida_eta.md`](02_termodinamica_extendida_eta.md) | Alcance de la Termodinámica Extendida (Axioma 7 · ETA) y límites de $T$ en sistemas no térmicos. | `T26`, `T38a–T38c` |
| 03 | [`03_fronteras_pcp_estocastico_caos.md`](03_fronteras_pcp_estocastico_caos.md) | Falsaciones del PCP puntual en ruido térmico (`exp07`) y caos determinista (Lorenz 63). | `T12–T13`, `T32a–T32c` |
| 04 | [`04_navier_stokes_y_turbulencia.md`](04_navier_stokes_y_turbulencia.md) | No-reclamo sobre el Problema del Milenio 3D; falsación de amplitud 2D (`exp06`) y paso a fase $`\Phi_k`$. | `T22–T25`, `T33a–T33c` |
| 05 | [`05_analogias_cuanticas_holograficas.md`](05_analogias_cuanticas_holograficas.md) | Separación entre álgebra general (RQA / AUH) y mecánica cuántica ($\hbar$) o gravedad cuántica. | `T11`, `T35a–T35c` |
| 06 | [`06_consistencia_informacional_aic.md`](06_consistencia_informacional_aic.md) | Corrección dimensional de $\sqrt{\cdot}$ a $(\cdot)^{1/3}$ en AIC y alcance 1D vs. $n\times n$. | `T39a–T39d` |

## Protocolo Metodológico Relacionado

- **Protocolo TEEA de Descubrimiento Científico Asistido por Espacio Latente:** [`docs/TEEA_LATENT_DISCOVERY_PROTOCOL.md`](../TEEA_LATENT_DISCOVERY_PROTOCOL.md) — especifica el bucle operativo Humano + Espacio Latente LLM + Lean 4 (`T19–T20`) + Falsación Numérica No Circular usado para construir y auditar ECIT v3.
