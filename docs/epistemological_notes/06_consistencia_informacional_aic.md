---
title: "Nota 06: Consistencia Informacional (AIC, Axioma 8) y Corrección Dimensional"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Nota 06: Consistencia Informacional (AIC, Axioma 8) y Corrección Dimensional

## Objeción esperable
> *"En la primera redacción del paper fundacional, el denominador de $`\mathfrak{I}_{\text{ICE}}`$ tenía una raíz cuadrada $`\sqrt{\det\Sigma_I \det\Sigma_C \det\Sigma_E}`$, lo que rompía la invariancia de escala al cambiar de unidades. Además, ¿está realmente demostrada la positividad para matrices de covarianza de dimensión arbitraria $n \times n$?"*

## Auditoría transparente de la corrección
La auditoría formal detectó exactamente esa inconsistencia dimensional: si se reescala $`\Sigma_X \mapsto \lambda\Sigma_X`$ en dimensión $n$, cada determinante escala como $s = \lambda^n$, por lo que $\sqrt{s^3} = s^{3/2} \neq s$. Al corregir el denominador a la **media geométrica de los tres determinantes** $`(\det\Sigma_I \det\Sigma_C \det\Sigma_E)^{1/3}`$ —actualizada tanto en la ecuación como en la prosa de `paper/Spanish/ecit_first_paper_es.md`—, el cociente se vuelve estrictamente adimensional.

## Qué está demostrado en Lean 4
La Capa 14 (`InformationalConsistency.lean`) certifica cuatro resultados exactos:

1. **AM–GM cúbica algebraica:** [`aic_amgm_three_cube`](../../formalization/ECIT/InformationalConsistency.lean#L42) demuestra $27\,abc \le (a+b+c)^3$ para todo $a, b, c \ge 0$.
2. **Invariancia exacta de escala:** [`aic_scale_invariant`](../../formalization/ECIT/InformationalConsistency.lean#L63) demuestra que $`\mathfrak{I}_{\text{ICE}}`$ es estrictamente invariante bajo $d \mapsto s\cdot d$ ($s > 0$) gracias al exponente $1/3$.
3. **Cota inferior sinérgica:** [`aic_lower_bound_log2_three`](../../formalization/ECIT/InformationalConsistency.lean#L88) demuestra $`\mathfrak{I}_{\text{ICE}} \ge \log_2 3 > 0`$ siempre que se cumpla la cota de Minkowski–AM–GM $`3(d_I d_C d_E)^{1/3} \le d_{\text{tot}}`$.
4. **Positividad incondicional en 1D:** [`aic_scalar_strictly_positive`](../../formalization/ECIT/InformationalConsistency.lean#L104) cierra la prueba completa sin hipótesis externas para varianzas escalares ($n = 1$, $`d_{\text{tot}} = d_I + d_C + d_E`$).

## Qué sigue abierto
Para matrices de covarianza definidas positivas de dimensión arbitraria $n \times n$, la condición `hmink` de `T39c` se sigue clásicamente de la desigualdad de determinantes de Minkowski $`(\det(\Sigma_I + \Sigma_C + \Sigma_E))^{1/n} \ge (\det\Sigma_I)^{1/n} + (\det\Sigma_C)^{1/n} + (\det\Sigma_E)^{1/n}`$. Formalizar la prueba matricial general de Minkowski directamente en Mathlib (evitando tomar `hmink` como hipótesis en $n > 1$) queda como mejora futura de ingeniería formal.
