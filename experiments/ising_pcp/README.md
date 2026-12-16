# IDEA-005 — Prototipo Numérico Ising 2D: Persistencia Contextual $PC(I)$, Disipación PCP y Métrica Hessiana-Fisher $g_{ab}$

Este experimento implementa una simulación física real del **modelo de Ising ferromagnético 2D** ($J = 1$, $k_B = 1$, $h = 0$, red cuadrada periódica $L \times L$) mediante Monte Carlo Metropolis-Hastings vectorizado en tablero de ajedrez (balance detallado exacto) para evaluar si los funcionales de **ECIT** detectan la transición de fase en torno a la temperatura crítica exacta de Onsager:

$$T_c^{\text{Onsager}} = \frac{2}{\ln(1 + \sqrt{2})} \approx 2.2692$$

## Vínculo con el Corpus Teórico y Formalización Lean 4

- **Tasa de tiempo relacional $d\tau/dT = 1/\sqrt{1 + (\mathcal{R}')^2} \in (0, 1]$:** [`ECIT/RelationalTime.lean`](../../formalization/ECIT/RelationalTime.lean#L24) ([`timeRate_pos`](../../formalization/ECIT/RelationalTime.lean#L42), [`timeRate_le_one`](../../formalization/ECIT/RelationalTime.lean#L48)).
- **Disipación PCP $\dot{\mathcal{R}}_{\text{PCP}} = -(\mathcal{R}')^2 \le 0$ y relajación de Lyapunov:** [`ECIT/PCP.lean`](../../formalization/ECIT/PCP.lean#L35) ([`pcp_dissipation_nonpos`](../../formalization/ECIT/PCP.lean#L41), [`pcp_lyapunov_antitone`](../../formalization/ECIT/PCP.lean#L53)).
- **Métrica contextual Hessiana-Fisher $g_{ab}$:** [`theory/fuerza_energia_campo/fuerza_energia_campo.md`](../../theory/fuerza_energia_campo/fuerza_energia_campo.md).

## Observables Medidos (Sin Mock ni Circularidad)

1. **Persistencia contextual $PC(I; T) = \langle |m| \rangle_T \cdot \max(0, q_1(T)) \in [0, 1]$**, donde $q_1(T) = \langle \frac{1}{N} \sum_i s_i(t) s_i(t+1) \rangle$ es la retención estructural de espines tras un paso contextual de Metropolis, y potencial de inestabilidad $\mathcal{R}(T) = 1 - PC(I; T)$.
2. **Disipación PCP $\dot{\mathcal{R}}_{\text{PCP}}(T) = -(\mathcal{R}'(T))^2 \le 0$** y **tasa de tiempo relacional $d\tau/dT$**: su mínimo agudo localiza el régimen de máxima sensibilidad contextual (ralentización crítica).
3. **Volumen de la métrica Hessiana-Fisher $\sqrt{\det g_{ab}(T)}$** sobre el plano $(\beta, \beta h)$, construido directamente desde las fluctuaciones canónicas intensivas $\mathrm{Var}(E)/N$, $\mathrm{Var}(M)/N$ y $\mathrm{Cov}(E, |M|)/N$.
4. **Prueba dinámica de Lyapunov (quench $T = \infty \to T = 1.80 < T_c$):** verifica el descenso neto del potencial $\mathcal{R}(t) = 1 - |m(t)|$ hacia el atractor ferromagnético con disipación PCP no positiva en toda la trayectoria.

## Resultados Empíricos Reproducibles (`seed=42`, corrida completa)

Reportes completos en [`outlet/experiments/ising_pcp_report.json`](../../outlet/experiments/ising_pcp_report.json) y gráfico en [`outlet/experiments/ising_pcp_phase_transition.png`](../../outlet/experiments/ising_pcp_phase_transition.png).

| Tamaño de red $L$ | $\hat{T}_c$ (Disipación PCP / $d\tau/dT$) | $\hat{T}_c$ (Métrica Fisher $\sqrt{\det g}$) | $\hat{T}_c$ (Susceptibilidad $\chi$) | $\min (d\tau/dT)$ | Error $|\hat{T}_c^{\text{PCP}} - T_c^{\text{Onsager}}|$ |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 16 | 2.4088 | 2.4471 | 2.3324 | 0.4505 | 0.1396 |
| 24 | 2.3324 | 2.4471 | 2.4088 | 0.4331 | 0.0632 |
| 32 | **2.3706** | **2.3706** | **2.3706** | **0.3718** | **0.1014** |

- En $L = 32$, los tres estimadores (disipación PCP / tiempo relacional, volumen de métrica Hessiana-Fisher $\sqrt{\det g_{ab}}$ y susceptibilidad estándar $\chi$) coinciden exactamente en $\hat{T}_c = 2.3706$ (desplazamiento positivo de tamaño finito esperado para condiciones periódicas, convergiendo a $T_c^{\text{Onsager}} \approx 2.2692$ como $\mathcal{O}(L^{-1})$).
- En la prueba dinámica de *quench* ($L = 32$, $T = 1.80$, 120 barridos, 8 réplicas), $\mathcal{R}(t)$ cae de $0.9727$ a $0.1399$ (descenso neto de Lyapunov $= 0.8328$) con $\dot{\mathcal{R}}_{\text{PCP}} \le 0$ en todos los pasos.
- Todos los invariantes formales auditados (`T1_T2_time_rate_in_0_1`, `T12_pcp_dissipation_nonpos`, `fisher_metric_psd`, `T13_quench_lyapunov_descent`) resultan `True`.

## Uso

```bash
# Corrida rápida (< 4s, usada por CI)
python3 experiments/ising_pcp/ising_pcp.py --fast --out-dir results

# Corrida completa con escalamiento de tamaño finito (L = 16, 24, 32)
python3 experiments/ising_pcp/ising_pcp.py --out-dir outlet/experiments
```
