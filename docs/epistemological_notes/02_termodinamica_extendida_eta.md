---
title: "Nota 02: Alcance de la Termodinámica Extendida (Axioma 7 · ETA)"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Nota 02: Alcance de la Termodinámica Extendida (Axioma 7 · ETA)

## Objeción esperable
> *"Escribir $`d\mathfrak{S} = \delta\mathcal{R}/T + \mu\,d\mathcal{N} - \sum_{k=1}^\infty \theta_k\,d\Lambda_k`$ parece temerario: mezcla un funcional abstracto $\mathcal{R}$ con temperatura termodinámica $T$, introduce una serie infinita sin criterio de convergencia y sugiere aplicarla incluso a algoritmos o mercados donde no existe equilibrio térmico."*

## Qué está demostrado en Lean 4
La formalización en `SecondaryAxioms.lean` no postula una nueva ley física universal; verifica tres propiedades estructurales exactas del balance truncado a $M$ modos emergentes:

1. **Límite de correspondencia clásica:** [`eta_classical_thermodynamic_limit`](../../formalization/ECIT/SecondaryAxioms.lean#L102) demuestra que, cuando los parámetros de orden emergente permanecen estacionarios ($`d\Lambda_k = 0`$), el balance se reduce exactamente a $d\mathfrak{S} = \delta\mathcal{R}/T + \mu\,d\mathcal{N}$.
2. **Consistencia condicional con el PCP:** [`eta_pcp_order_creation_bound`](../../formalization/ECIT/SecondaryAxioms.lean#L111) demuestra que, en un sistema cerrado ($d\mathcal{N} = 0$) con $T > 0$, si existe disipación PCP ($\delta\mathcal{R} \le 0$) y producción neta no negativa de orden ($`\sum \theta_k d\Lambda_k \ge 0`$), entonces $d\mathfrak{S} \le 0$. No "demuestra" la segunda ley; formaliza que reducir entropía interna al autoorganizarse exige compensación entrópica con el entorno.
3. **Coherencia dimensional de primera ley:** [`eta_relational_energy_identity`](../../formalization/ECIT/SecondaryAxioms.lean#L123) demuestra que, para todo $T > 0$, el balance equivale a $`T\,d\mathfrak{S} = \delta\mathcal{R} + T\mu\,d\mathcal{N} - T\sum \theta_k d\Lambda_k`$. Esto fija que $\delta\mathcal{R}$ debe tener dimensiones de energía, en línea con la calibración de Langevin en unidades de $`k_B T`$ verificada en [`einstein_fluctuation_dissipation_constraint`](../../formalization/ECIT/RCalibration.lean#L48).

## Qué está falsado o acotado
En sistemas térmicos fuera de equilibrio con fluctuaciones finitas ($T > 0$), la desigualdad $\delta\mathcal{R} \le 0$ **no vale trayectoria por trayectoria** (ver Nota 03); por tanto, la hipótesis `hpcp` de `T38b` debe interpretarse a nivel determinista o de promedio de ensamble.

## Qué sigue abierto
En sistemas no térmicos (algoritmos evolutivos, mercados financieros o cognición), $T$ no es una temperatura física de baño térmico, sino un **parámetro efectivo de exploración o ruido** cuya identificación operacional debe definirse y testearse caso por caso sin asumir equivalencia con la termodinámica estadística de equilibrio.
