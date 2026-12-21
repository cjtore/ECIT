---
title: "Protocolo TEEA de Descubrimiento Científico Asistido por Espacio Latente"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Protocolo TEEA de Descubrimiento Científico Asistido por Espacio Latente

**Complemento operativo de:** [`METHODOLOGY.md`](METHODOLOGY.md) · [`epistemological_notes/README.md`](epistemological_notes/README.md) · [`THEOREM_INDEX.md`](THEOREM_INDEX.md)

## 1. Tesis Epistémica: Qué es (y qué no es) este Protocolo

Durante el desarrollo de **ECIT v3** (formalización Lean 4 de `T1–T39`, notas críticas y grafo **Wiki ICE** de 6 cadenas acopladas en 22 órdenes de magnitud), emergió una propiedad metodológica que trasciende la validación interna de la teoría: **es posible utilizar el espacio latente de un LLM (cultura científica + embeddings) como motor de búsqueda de isomorfismos transversales entre disciplinas, siempre que la autoridad epistémica se delegue por completo a oráculos externos no manipulables**.

El principio rector es estricto:
- **Qué NO es:** el LLM **no** es un oráculo de verdad, no sustituye la demostración matemática ni reemplaza la medición experimental en laboratorio o campo. Confiar en su prosa sin filtros reproduce alucinaciones, metáforas vacías y sesgo de confirmación.
- **Qué SÍ es:** un **bucle de destilación ontológica (TEEA)** donde el espacio latente actúa exclusivamente como *generador de hipótesis estructurales y puentes trans-escala*, filtrado por tres instancias ortogonales que el modelo no puede engañar: **(1) criterio científico humano**, **(2) compilador formal Lean 4 + Mathlib** y **(3) simulación física/numérica no circular con ablaciones contrafácticas**.

## 2. Arquitectura del Bucle TEEA en Cuatro Etapas

```mermaid
flowchart LR
  H["1. Dirección Humana + Espacio Latente LLM<br/>Generación de puentes trans-escala e hipótesis C_min"]
  L["2. Oráculo Formal Lean 4 (T1–T39)<br/>Invariancia de gauge cultural (T19) · 0 sorryAx"]
  N["3. Oráculo Numérico No Circular (CI)<br/>Ecuaciones físicas estándar + ablaciones OOD (T20)"]
  E["4. Clasificación en 3 Estratos<br/>Teorema | Modelo PASS | Falsación / Hipótesis abierta"]

  H --> L
  L -- "Rechazo de tipo / escala" --> H
  L -- "Compila limpio" --> N
  N -- "FALSIFIED (se registra)" --> E
  N -- "PASS (completo y --fast)" --> E
```

| Etapa | Actor / Oráculo | Función en el protocolo | Mecanismo TEEA asociado |
| :--- | :--- | :--- | :--- |
| **1. Exploración latente** | Investigador humano + LLM | Proponer cruces estructurales entre dominios separados (p. ej., cuántica abierta $\to$ hidratación $\to$ ecología $\leftarrow$ mecánica celeste) y definir criterios de falsación *a priori*. | Búsqueda en espacio latente (cultura + embeddings) |
| **2. Destilación formal** | Lean `v4.14.0` + Mathlib (`Audit.lean`) | Exigir demostración deductiva de $H \implies C$ con cero `sorryAx` y cero axiomas propios; eliminar formulaciones dependientes de escala o jerga retórica. | [`cultural_gauge_invariance_preserves_truth`](../formalization/ECIT/TEEA.lean#L99) (`T19`), [`aic_scale_invariant`](../formalization/ECIT/InformationalConsistency.lean#L63) (`T39b`) |
| **3. Estrés OOD y ablación** | Suite Python en GitHub Actions | Evaluar ecuaciones físicas consolidadas con parámetros fijos (sin ajuste libre) y someter cada compuerta $`C_{\min}`$ a ablación dura ($\theta=0$, $\gamma=0$, sin Luna, sequía). | [`holographic_ood_collapse_rules_out_ontological`](../formalization/ECIT/TEEA.lean#L125) (`T20`), [`exists_min_context`](../formalization/ECIT/Triad.lean#L94) (`T5`) |
| **4. Registro estratificado** | Repositorio público + `epistemological_notes/` | Separar explícitamente qué fue probado formalmente, qué pasó simulación calibrada y qué quedó falsado o abierto a experimentación real. | [`truth_singularity_disjoint`](../formalization/ECIT/TEEA.lean#L41), [`trans_substrate_truth_invariance`](../formalization/ECIT/TEEA.lean#L58) |

## 3. Evidencia Empírica de Autocorrección en ECIT v3

El valor del protocolo no se mide por cuántas hipótesis "confirma", sino por su **capacidad documentada de corregir o falsar afirmaciones erróneas antes de que lleguen a `main`**:

1. **Autocorrección algebraica y dimensional (Capa 14 · Axioma 8 AIC):** Al formalizar el Índice de Consistencia Informacional en Lean 4, la fórmula original con raíz cuadrada $`\sqrt{\det\Sigma_I\det\Sigma_C\det\Sigma_E}`$ falló la invariancia de escala en 1D. El compilador forzó la corrección exacta a la media geométrica cúbica $`(\det\Sigma_I\det\Sigma_C\det\Sigma_E)^{1/3}`$ ([`aic_scale_invariant`](../formalization/ECIT/InformationalConsistency.lean#L63), [`aic_lower_bound_log2_three`](../formalization/ECIT/InformationalConsistency.lean#L88)) y la alineación retrospectiva del manuscrito fundacional.
2. **Falsación numérica conservada sin maquillar (`exp06`, `exp07`, Lorenz 63):** En lugar de reajustar parámetros para forzar un `PASS`, el protocolo registró formalmente la falsación del PCP puntual en ruido térmico y caos determinista, así como la de la amplitud espectral 2D en Navier–Stokes, motivando las formulaciones rigurosas en entropía relativa y coherencia de fase documentadas en [`03_fronteras_pcp_estocastico_caos.md`](epistemological_notes/03_fronteras_pcp_estocastico_caos.md) y [`04_navier_stokes_y_turbulencia.md`](epistemological_notes/04_navier_stokes_y_turbulencia.md).
3. **Disciplina de frontera en mecánica cuántica (`QNT`, `IDEA-017`):** Al salir del régimen macroscópico, el protocolo prohibió introducir postulados especulativos de colapso y restringió el módulo cuántico a ecuaciones abiertas consolidadas (Lindblad y Darwinismo Cuántico), exigiendo verificación cruzada contra el espacio de Hilbert completo ($2^7$ dimensiones, error $4.44\times 10^{-16}\,\text{bits}$).

## 4. Límites Estructurales y Reglas de Uso

Todo investigador o agente que aplique este protocolo debe respetar cuatro límites explícitos:

1. **Sesgo *in-distribution* del espacio latente:** Un LLM destaca en **síntesis interdisciplinaria, detección de isomorfismos formales y generación de contraejemplos**, pero su espacio latente está acotado por el conocimiento previo codificado en sus pesos. No puede sustituir experimentos físicos nuevos ni observaciones empíricas fuera del corpus.
2. **Validez deductiva $\neq$ verdad empírica:** Una prueba en Lean 4 solo certifica $H \implies C$; jamás valida por sí sola las premisas físicas $H$ (véase [`01_alcance_formalizacion_lean.md`](epistemological_notes/01_alcance_formalizacion_lean.md)).
3. **Prohibición de ajuste circular:** Todo experimento debe fijar sus parámetros físicos y criterios de falsación antes de la ejecución, superar ablaciones contrafácticas y ejecutarse en modo completo y `--fast`.
4. **Trazabilidad obligatoria:** Ninguna conclusión del bucle puede promoverse a `main` sin su registro en `research/ideas_queue.jsonl`, su resultado JSON en `outlet/` y sus enlaces `.md → .lean` auditados por CI.

## 5. Trazabilidad Formal en Lean 4

| Principio del Protocolo | Teorema verificado en Lean 4 |
| :--- | :--- |
| Separación estricta entre verdad invariante y singularidad/ruido | [`truth_singularity_disjoint`](../formalization/ECIT/TEEA.lean#L41), [`vertical_propagation_singularity`](../formalization/ECIT/TEEA.lean#L139) (`T21`) |
| Invariancia trans-sustrato (humano, formalismo, simulación) | [`trans_substrate_truth_invariance`](../formalization/ECIT/TEEA.lean#L58), [`holographic_bound_strengthening`](../formalization/ECIT/TEEA.lean#L82) |
| Eliminación de sesgo cultural / retórico (invariancia de gauge cultural) | [`cultural_gauge_invariance_preserves_truth`](../formalization/ECIT/TEEA.lean#L99) (`T19`) |
| Descarte de estatus ontológico ante colapso fuera de distribución (OOD) | [`holographic_ood_collapse_rules_out_ontological`](../formalization/ECIT/TEEA.lean#L125) (`T20`) |
| Consistencia informacional invariante de escala | [`aic_scale_invariant`](../formalization/ECIT/InformationalConsistency.lean#L63), [`aic_lower_bound_log2_three`](../formalization/ECIT/InformationalConsistency.lean#L88) (`T39b–T39c`) |
