---
title: "Nota 03: Fronteras del PCP bajo Ruido Térmico y Caos Determinista"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Nota 03: Fronteras del PCP bajo Ruido Térmico y Caos Determinista

## Objeción esperable
> *"Afirmar que un funcional $\mathcal{R}(t)$ decrece monótonamente ($d\mathcal{R}/dt \le 0$) contradice las fluctuaciones térmicas en sistemas estocásticos a $T > 0$ y el comportamiento no monótono de atractores caóticos."*

## Qué está demostrado en Lean 4
Los teoremas originales [`pcp_dissipation_rate`](../../formalization/ECIT/PCP.lean#L35) y [`pcp_lyapunov_antitone`](../../formalization/ECIT/PCP.lean#L53) valen estrictamente bajo dinámicas gradientes deterministas. Para incorporar explícitamente su frontera estocástica, la Capa 11 formalizó:

- **Violación puntual a $T > 0$:** [`stochastic_trajectory_pcp_violation`](../../formalization/ECIT/StochasticSpectralBounds.lean#L46) demuestra que, en una trayectoria individual con disipación $d \ge 0$ y fluctuación térmica $\eta > d$, se produce inevitablemente $\Delta\mathcal{R} = -d + \eta > 0$.
- **Restauración a nivel de ensamble:** [`ensemble_pcp_monotone_zero_mean_noise`](../../formalization/ECIT/StochasticSpectralBounds.lean#L53) prueba que, al promediar sobre un ensamble finito con pesos no negativos y ruido de media nula, la monotonía decreciente se recupera.
- **Lyapunov de ensamble (Gibbs / KL):** [`ensemble_kl_nonneg`](../../formalization/ECIT/StochasticSpectralBounds.lean#L71) establece la no-negatividad de la divergencia de Kullback–Leibler como funcional natural de relajación de distribuciones.

## Qué está falsado o acotado empíricamente
La batería de estrés del repositorio confirmó estas fronteras experimentalmente:
- En `exp07_spin_glass_adversarial` (vidrio de espín a temperatura finita), el PCP puntual sobre trayectorias individuales fue explícitamente marcado como **`FALSIFIED`**.
- En caos determinista (atractor de Lorenz 63, `IDEA-007`), $\mathcal{R}(t)$ oscila a lo largo de trayectorias individuales sin decaer monótonamente hacia un punto fijo.

## Qué sigue abierto
Determinar en qué clases de sistemas caóticos forzados-disipativos el funcional de ensamble sobre la medida invariante (SRB) o sobre coarse-graining de Markov recupera una ley de relajación cuantitativa análoga a `T32c`.
