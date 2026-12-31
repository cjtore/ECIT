# Guía Intuitiva de los 4 Axiomas Secundarios de ECIT v4 (`IDEA-033` / `exp31`)

Esta guía presenta **cuatro modelos mínimos (1–2 variables)** verificables a mano —con solución analítica cerrada y verificación numérica independiente mediante dos integradores rígidos (`Radau` y `BDF`) en [`experiments/exp31_v4_axioms_toy_models.py`](../experiments/exp31_v4_axioms_toy_models.py)— para explicar de manera directa los cuatro axiomas secundarios promovidos en ECIT v4:

1. **`AX:NZM`** — Memoria Contextual No-Markoviana (Nakajima–Zwanzig, Capa 15).
2. **`AX:NAF`** — Facilitación Asistida por Ruido (Capa 16).
3. **`AX:FSW`** — Sustitución de Fuente FEC con Ventana Habitable Acotada (Capa 17).
4. **`AX:MCG`** — Compuerta Conjuntiva Mixta / $`C_{\min}`$ de Polaridad Invertida (Capa 18).

> **Calibración epistémica:** En esta guía se distinguen explícitamente tres niveles: **(i) teoremas formales** verificados en Lean 4 (enlazados por nombre exacto de declaración), **(ii) modelos mínimos analíticos y simulaciones ODE calibradas** ejecutadas en `exp31` (`seed=42`, paridad bit-a-bit contra `outlet/exp31_v4_axioms_toy_models.json`), y **(iii) límites de validez e hipótesis abiertas** que permanecen fuera de la prueba formal.

![Figura diagnóstica de 4 paneles de exp31](../experiments/exp31_v4_axioms_toy_models.png)

---

## 1. `AX:NZM` — Memoria No-Markoviana (Qubit amortiguado + 1 modo auxiliar)

### Idea física en una frase
Si un sistema pierde información hacia un entorno que **no olvida instantáneamente**, parte de esa información puede **volver temporalmente** al sistema (retroflujo $`\mathcal{N}_{\text{BLP}} > 0`$), pero solo si el acoplamiento es lo bastante fuerte como para invertir el signo de la tasa efectiva de decaimiento.

### Ecuaciones mínimas (2 variables)
Consideremos la amplitud de distinguibilidad $x(t)$ de un sistema cuántico elemental acoplado con fuerza $g$ a un único modo ambiental auxiliar $y(t)$ que se amortigua a tasa $\lambda$:

$$
\dot{x} = -g\, y, \qquad \dot{y} = g\, x - \lambda\, y, \qquad x(0) = 1,\quad y(0) = 0.
$$

Al despejar $`y(t) = g \int_0^t e^{-\lambda(t-s)} x(s)\,ds`$, la ecuación se reescribe exactamente como la ecuación integro-diferencial de Nakajima–Zwanzig con núcleo $`K(\tau) = g^2 e^{-\lambda\tau}`$:

$$
\dot{x}(t) = -\int_0^t g^2 e^{-\lambda(t-s)} x(s)\,ds.
$$

Definimos la distinguibilidad $D(t) = |x(t)|$, el flujo local $\sigma(t) = \dot{D}(t)$, la tasa efectiva local $`\gamma_{\text{eff}}(t) = -\sigma(t)/D(t)`$ y la medida de Breuer–Laine–Piilo $`\mathcal{N}_{\text{BLP}}(T) = \int_0^T \max(0, \sigma(t))\,dt`$.

### Solución analítica y régimen activo (`2g > λ`)
Con $g = 2.0$, $\lambda = 0.8$ ($2g = 4.0 > 0.8$) y $`\Omega = \sqrt{g^2 - (\lambda/2)^2} \approx 1.9596`$:

$$
x(t) = e^{-\frac{\lambda}{2}t}\left(\cos(\Omega t) + \frac{\lambda}{2\Omega}\sin(\Omega t)\right).
$$

Cada vez que $x(t)$ cruza cero y rebota, $D(t) = |x(t)|$ crece ($\sigma(t) > 0$, $`\gamma_{\text{eff}}(t) < 0`$), generando retroflujo medible en el horizonte $T = 10$:

- **Valor analítico vs. numérico (`exp31`):** $`\mathcal{N}_{\text{BLP}}^{\text{ana}} = 1.088742`$ frente a $`\mathcal{N}_{\text{BLP}}^{\text{num}} = 1.088736`$ (error absoluto $`5.45 \times 10^{-6}`$, error máximo de trayectoria $`4.87 \times 10^{-12}`$, `Radau` vs. `BDF` $`1.49 \times 10^{-9}`$, $`\min \gamma_{\text{eff}} = -24.15 < 0`$).

### Qué cambia en las 2 ablaciones negativas
1. **Límite sin memoria GKSL ($`\dot{x} = -\Gamma_M x`$, $`\Gamma_M = 0.8`$):** $`D(t) = e^{-0.8 t}`$ decrece monótonamente, $`\gamma_{\text{eff}}(t) = 0.8 > 0`$ siempre y $`\mathcal{N}_{\text{BLP}} = 0.0`$ exacto — consistente con el teorema formal [`markovian_gksl_limit_zero_blp`](../formalization/ECIT/NonMarkovianMemory.lean#L161).
2. **Memoria persistente estrictamente positiva (sobreamortiguado $g = 0.6$, $\lambda = 2.5$, $2g < \lambda$):** aunque el baño retiene memoria finita $`\tau_{\text{mem}} = 1/\lambda = 0.4 > 0`$, la solución con $`\mu = \sqrt{(\lambda/2)^2 - g^2}`$ es hiperbólica y nunca cambia de signo: $`\gamma_{\text{eff}}(t) \ge 0`$ en todo instante y $`\mathcal{N}_{\text{BLP}} = 0.0`$ exacto. Esto ilustra el núcleo de [`blpMeasure_eq_zero_iff`](../formalization/ECIT/NonMarkovianMemory.lean#L99), [`negative_decay_rate_enables_backflow`](../formalization/ECIT/NonMarkovianMemory.lean#L264) y [`nz_memory_backflow_pos_blp`](../formalization/ECIT/NonMarkovianMemory.lean#L283): **tener memoria no basta para tener retroflujo**; hace falta intercambio coherente con cambio de signo.

### Puente con axiomas fundamentales
- **`AX:TAU`:** en el sistema compuesto $(x, y)$, el tiempo relacional regularizado $`\tau_{SE}(t) = \int_0^t (1 + \|\dot{\mathbf{r}}_{SE}\|^2)^{-1/2}\,ds`$ es estrictamente creciente ($`\tau_{SE}(10) = 8.7833`$, $`\min \dot{\tau}_{SE} = 0.4472 > 0`$) incluso dentro de las ventanas donde $D(t)$ del subsistema reducido revive (41.9 % del tiempo) — reflejando [`relationalTime_strictMono`](../formalization/ECIT/RelationalTime.lean#L80) y [`composite_reduced_separation`](../formalization/ECIT/NonMarkovianMemory.lean#L303).
- **`AX:AIC`:** la correlación total triádica sobre $(|x|, |y|, |x y|)$ da exceso $`1.644\text{ bits}`$ ($p = 0.0050$, `triadic_coupled = True`) en el régimen activo, y colapsa exactamente a $`0.000\text{ bits}`$ (`triadic_coupled = False`) en la ablación GKSL sin modo auxiliar.

---

## 2. `AX:NAF` — Facilitación Asistida por Ruido (Dímero cuántico de 2 sitios)

### Idea física en una frase
Cuando dos sitios tienen una **barrera de desintonía energética** $\Delta \neq 0$ que bloquea el transporte coherente puro, un nivel **intermedio** de ruido de desfasaje $\gamma$ ensancha las líneas de energía y desbloquea la transferencia; pero demasiado ruido vuelve a congelar el sistema (efecto Zenón).

### Ecuaciones mínimas (red de 2 sitios con sumidero)
En un dímero de 2 sitios (donador $|1\rangle$, aceptor $|2\rangle$) con acoplamiento coherente $J$, desintonía $\Delta$, desfasaje puro $\gamma$, captura al sumidero $\kappa$ en el sitio 2 y pérdida radiativa $\Gamma$ en ambos sitios, la ecuación maestra de Lindblad para $`(p_1, p_2, u = \operatorname{Re}\rho_{12}, v = \operatorname{Im}\rho_{12})`$ con $`\tilde{\gamma} = \gamma + \Gamma + \kappa/2`$ es:

$$
\dot{p}_1 = -2Jv - \Gamma p_1, \qquad \dot{p}_2 = 2Jv - (\kappa + \Gamma) p_2,
$$

$$
\dot{u} = -\Delta v - \tilde{\gamma} u, \qquad \dot{v} = \Delta u + J(p_1 - p_2) - \tilde{\gamma} v.
$$

Integrando de $t = 0$ a $\infty$ con $`p_1(0) = 1`$, la eficiencia total de captura $`\eta(\gamma) = \kappa \int_0^\infty p_2(t)\,dt`$ se despeja en 4 líneas de álgebra exactamente como el perfil racional [`nafEfficiency`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L54):

$$
\eta(\gamma) = \frac{a\,\tilde{\gamma}}{b + c\,\tilde{\gamma} + d\,\tilde{\gamma}^2}, \qquad a = \frac{2\kappa J^2}{\Gamma(\kappa + \Gamma)},\quad b = \Delta^2,\quad c = \frac{2 J^2}{\Gamma}\left(1 + \frac{\Gamma}{\kappa + \Gamma}\right),\quad d = 1.
$$

### Óptimo único verificable a mano (`Δ = 4, J = 1, κ = 1, Γ = 0.2`)
Por el teorema formal [`naf_unique_optimum_at_sqrt`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L129), el máximo único ocurre exactamente en:

$$
\tilde{\gamma}^* = \sqrt{\frac{b}{d}} = |\Delta| = 4.0 \implies \gamma^* = |\Delta| - \Gamma - \frac{\kappa}{2} = 3.30.
$$

- **Resultados (`exp31`):** $`\eta(0) = 0.23658`$ sube a un pico unimodal estricto $`\eta(\gamma^* = 3.30) = 0.42373`$ (**ganancia $`1.79\times`$**), con error analítico vs. Lindblad ODE de apenas $`1.11 \times 10^{-13}`$ y acuerdo `Radau` vs. `BDF` de $`5.71 \times 10^{-12}`$.

### Qué cambia en las 3 ablaciones negativas
1. **Sin ruido ($\gamma = 0$):** el sistema queda atrapado por la desintonía $\Delta = 4$; eficiencia basal $`\eta(0) = 0.23658`$.
2. **Ruido extremo / régimen Zenón ($`\gamma = 100 \gg \gamma^*`$):** las coherencias se destruyen antes de transferir población y $`\eta(100) = 0.07406`$ (colapso asintótico formalizado en [`naf_zeno_asymptotic_collapse`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L217) y ventana acotada en [`naf_contextual_window_exists`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L249)).
3. **Régimen supra-umbral / sin barrera ($\Delta = 0$):** al desaparecer la barrera, $b = \Delta^2 = 0$ y la fórmula colapsa exactamente a $`\eta_{\Delta=0}(\gamma) = a / (c + \tilde{\gamma})`$, estrictamente decreciente para todo $\gamma \ge 0$ ($`\eta(0) = 0.67385 > \eta(3.30) = 0.53191`$), reproduciendo [`naf_suprathreshold_monotone_degradation`](../formalization/ECIT/NoiseAssistedFacilitation.lean#L328).

### Puente con axiomas fundamentales
- **`AX:APC` y `AX:AIC`:** dentro de la rama de facilitación, la variación conjunta del acoplamiento coherente $I = J$ y el ruido contextual $C = \gamma$ genera un acoplamiento triádico significativo sobre $E = \eta$ ($`2.167\text{ bits}`$ de exceso, $p = 0.0050$, `triadic_coupled = True`); al anular el acoplamiento $J = 0$ (límite local desconectado de [`apc_classical_local_limit`](../formalization/ECIT/PrimaryAxioms.lean#L90)), la emergencia y el exceso informacional caen a $0.000\text{ bits}$.

---

## 3. `AX:FSW` — Sustitución de Fuente FEC (Balance disipativo de 1 variable)

### Idea física en una frase
Si desaparece la fuente primaria de energía ($`u_1 = 0`$, como la luz solar en un océano subsuperficial o una fumarola abisal), una fuente sustituta $`u_2`$ puede sostener la viabilidad **solo dentro de una ventana acotada**: demasiado poco no cubre el mantenimiento $`F_{\min}`$, y demasiado excede el límite de sobrecarga o toxicidad $`u_{\max}`$.

### Ecuación mínima (1 variable)
Sea $B(t) \ge 0$ la biomasa o estructura disipativa sostenida por un flujo energético libre efectivo $`F_{\text{eff}}(u_1, u_2, \eta_{\text{acc}}) = \eta_{\text{acc}}(\kappa_1 u_1 + \kappa_2 u_2)`$, atenuado por sobrecarga $`(1 - u_2/u_{\max})`$ y sujeto a costo de mantenimiento $`F_{\min}`$ y saturación logística $\mu B$:

$$
\frac{dB}{dt} = \left[ F_{\text{eff}}(u_1, u_2, \eta_{\text{acc}})\left(1 - \frac{u_2}{u_{\max}}\right) - F_{\min} - \mu B \right] B.
$$

Su equilibrio estable exacto es $`B^* = \frac{1}{\mu}\max\!\big(0,\, F_{\text{eff}}(1 - u_2/u_{\max}) - F_{\min}\big)`$, cuya estructura bilateral espeja la viabilidad formal [`fswViability`](../formalization/ECIT/FECSubstitution.lean#L80).

### Ventana habitable afótica (`u₁ = 0`, `κ₂ = 2, F_min = 0.5, u_max = 4, η_acc = 1, μ = 1`)
Con $`u_1 = 0`$, el crecimiento neto $`r(u_2) = 2 u_2 (1 - u_2/4) - 0.5`$ es una parábola cóncava positiva exactamente dentro de la ventana acotada:

$$
u_\pm = \frac{u_{\max}}{2}\left(1 \pm \sqrt{1 - \frac{4 F_{\min}}{\eta_{\text{acc}} \kappa_2 u_{\max}}}\right) = [0.2679,\; 3.7321], \qquad u_{\text{opt}} = \frac{u_{\max}}{2} = 2.00 \; (\xi_{\text{opt}} = 0.50).
$$

- **Resultados (`exp31`):** en el óptimo interior $`u_{\text{opt}} = 2.00`$, $`B^*_{\text{num}} = 1.50000`$ coincide con el valor analítico $`1.50000`$ (error máximo en toda la malla $`2.94 \times 10^{-10}`$, `Radau` vs. `BDF` $`8.62 \times 10^{-12}`$), verificando la ventana bilateral de [`bilateral_habitable_window`](../formalization/ECIT/FECSubstitution.lean#L136) y el óptimo interior de [`interior_optimum_exists`](../formalization/ECIT/FECSubstitution.lean#L240).

### Qué cambia en las 3 ablaciones negativas (todas con `u₁ = 0`)
1. **Sin fuentes ($`u_1 = u_2 = 0`$):** $`r = -F_{\min} = -0.5 < 0 \implies B^* \to 0`$ (`2.94e-10` en $T = 40$), en línea con [`zero_source_collapse`](../formalization/ECIT/FECSubstitution.lean#L168).
2. **Sin aceptor / gradiente ($`\eta_{\text{acc}} = 0`$ aun con $`u_2 = u_{\text{opt}}`$):** $`F_{\text{eff}} = 0 \implies B^* \to 0`$ (`2.94e-10`), en línea con [`zero_acceptor_collapse`](../formalization/ECIT/FECSubstitution.lean#L183).
3. **Sobrecarga ($`u_2 = 4.5 \ge u_{\max}`$):** el factor $`(1 - u_2/u_{\max}) < 0`$ vuelve negativo el balance neto y colapsa $`B^* \to 0`$ (`5.19e-18`).

### Puente con axiomas fundamentales
- **`AX:ETA` y `AX:APC`:** en el óptimo interior, el flujo energético libre $`F_{\text{eff}} = 4.0`$ sostiene una producción disipativa estrictamente positiva $`\sigma_{\text{diss}} = F_{\min} + \mu (B^*)^2 = 2.75 > F_{\min}`$ ([`eta_relational_energy_identity`](../formalization/ECIT/SecondaryAxioms.lean#L123)), mientras que anular fuentes reduce a cero el flujo contextual ([`fsw_apc_local_limit_bridge`](../formalization/ECIT/FECSubstitution.lean#L349)).
- **`AX:AIC`:** variando $`I = u_2`$ y $`C = \eta_{\text{acc}}`$ dentro de la ventana habitable se obtiene un exceso triádico de $`2.050\text{ bits}`$ ($p = 0.0050$, `triadic_coupled = True`), que colapsa a $`0.000\text{ bits}`$ al anular el aceptor.

---

## 4. `AX:MCG` — Compuerta Conjuntiva Mixta y Dualidad de Déficit (`T59`)

### Idea física en una frase
En sistemas biológicos de emergencia colectiva (agregación de *Dictyostelium* ante inanición o enjambre de neutrófilos ante lesión tisular), disparar la respuesta con una sola señal causaría **falsas alarmas destructivas** en tejido sano. El sistema exige simultáneamente **carencia de integridad** ($`N < N_{\text{crit}}`$) **y presencia de señal difusiva** ($`L > L_{\text{crit}}`$).

### Ecuaciones mínimas (2 variables + respuesta ODE)
Con $`N_{\max} = 1.0`$, $`N_{\text{crit}} = 0.35`$, $`L_{\text{crit}} = 0.30`$ y exponente de Hill $n = 10$:

$$
g_{\text{def}}(N) = \frac{1}{1 + (N / N_{\text{crit}})^n}, \qquad g_{\text{sig}}(L) = \frac{L^n}{L^n + L_{\text{crit}}^n},
$$

$$
G_{\text{AND}}(N, L) = g_{\text{def}}(N)\, g_{\text{sig}}(L), \qquad G_{\text{OR}}(N, L) = g_{\text{def}}(N) + g_{\text{sig}}(L) - g_{\text{def}}(N)\, g_{\text{sig}}(L),
$$

acopladas a la relajación lineal $`\tau_A \dot{A} = G(N, L) - A`$ ($`\tau_A = 0.5`$, equilibrio exacto $`A^* = G(N, L)`$).

### ¿Por qué el umbral invertido es una resta ($`\tilde{N} = N_{\max} - N`$) y NO $`1/C_{\min}`$?
Esta distinción matemática es clave:

1. **Sin singularidad en $N = 0$:** si usáramos $1/N$, el estado de carencia total ($N = 0$, tejido completamente dañado o inanición total) divergería a $+\infty$, rompiendo la acotación del espacio de estados y de la métrica. Con la **involución de déficit** $`\tilde{N} = N_{\max} - N`$, el dominio $`[0, N_{\max}]`$ se mapea biyectivamente sobre sí mismo, y $N = 0$ corresponde simplemente al déficit máximo finito $`\tilde{N} = N_{\max}`$.
2. **Involución exacta e isomorfismo de orden (`T59`):** aplicar la resta dos veces devuelve exactamente el estado original ($`N_{\max} - (N_{\max} - N) = N`$, error numérico $`5.55 \times 10^{-17}`$) y convierte el cuadrante mixto en una compuerta conjuntiva positiva estándar de la Tríada ([`exists_min_context`](../formalization/ECIT/Triad.lean#L94)):

$$
(N < N_{\text{crit}} \;\wedge\; L > L_{\text{crit}}) \iff (\tilde{N} > \tilde{N}_{\text{crit}} \;\wedge\; L > L_{\text{crit}}), \qquad \tilde{N}_{\text{crit}} = N_{\max} - N_{\text{crit}} = 0.65.
$$

Además, el canal dual $`\tilde{g}_{\text{def}}(\tilde{N}) = g_{\text{def}}(N_{\max} - \tilde{N})`$ pasa a ser **estrictamente creciente** en $`\tilde{N}`$, preservando la arquitectura uniforme de $`C_{\min}`$ demostrada formalmente en [`inverted_cmin_duality_iso`](../formalization/ECIT/MixedConjunctiveGate.lean#L231).

### Brecha de falsas alarmas (`AND` vs. `OR`) y ablaciones (`exp31`)
- **Identidad dual (`T59`):** coincidencia discreta **100.0 %** en toda la grilla $81 \times 81$ fuera de frontera, con canal dual estrictamente monótono creciente.
- **Cuadrante activo ($`N = 0.15 < N_{\text{crit}}`$, $`L = 0.70 > L_{\text{crit}}`$):** $`G_{\text{AND}} = 0.99958`$, tasa de verdaderos positivos $`\text{TPR}_{\text{AND}} = 100.0\%`$.
- **Ablación de estado sano ($`N \ge N_{\text{crit}} + 0.15`$, $`L \ge L_{\text{crit}} + 0.15`$; punto nominal $N = 0.80, L = 0.70$):**
  - Bajo **`AND`**: $`G_{\text{AND}}(0.80, 0.70) = 2.57 \times 10^{-4} \ll \theta_{\text{act}} = 0.50`$, tasa de falsas alarmas **$`\text{FPR}_{\text{AND}} = 0.0\%`$** ([`healthy_tissue_suppression`](../formalization/ECIT/MixedConjunctiveGate.lean#L169)).
  - Bajo **`OR`**: $`G_{\text{OR}}(0.80, 0.70) = 0.99979`$, tasa de falsas alarmas **$`\text{FPR}_{\text{OR}} = 100.0\%`$** (brecha de $+100.0$ puntos porcentuales, [`conjunctive_eliminates_false_alarm`](../formalization/ECIT/MixedConjunctiveGate.lean#L207)).
- **Ablación sin señal ($N = 0.15$, $L = 0.0$):** $`G_{\text{AND}} = 0.0`$ exacto ([`zero_signal_suppression`](../formalization/ECIT/MixedConjunctiveGate.lean#L187)), mientras que $`G_{\text{OR}} = 0.99979`$ seguiría disparando erróneamente.
- **Verificación ODE:** error analítico máximo $`3.06 \times 10^{-7}`$ y diferencia `Radau` vs. `BDF` $`4.68 \times 10^{-10}`$.

### Puente con axiomas fundamentales
- **`AX:APC` y `AX:AIC`:** la compuerta exige transporte difusivo no local de señal $L$ junto con déficit local $`\tilde{N}`$ ([`mcg_apc_local_limit_bridge`](../formalization/ECIT/MixedConjunctiveGate.lean#L313)). En la evaluación `AX:AIC` con piso observacional $`\sigma_{\text{obs}} = 10^{-3}`$, el régimen mixto activo muestra acoplamiento triádico genuino ($`1.237\text{ bits}`$ de exceso, $p = 0.0050$, `triadic_coupled = True`), mientras que tanto la ablación de tejido sano ($`0.000\text{ bits}`$, $p = 0.9602$) como la ablación $L = 0$ ($`0.000\text{ bits}`$, $p = 1.0$) desacoplan limpiamente (`triadic_coupled = False`).

---

## 5. Mapa de Síntesis: Conexión con los Axiomas Fundamentales

| Axioma secundario | Sistema mínimo (`exp31`) | Firma cuantitativa clave | Ablaciones que colapsan la emergencia | Puente con axiomas fundamentales |
| :--- | :--- | :--- | :--- | :--- |
| **`AX:NZM`** | 2 modos $(x, y)$ lineales | $`\mathcal{N}_{\text{BLP}} = 1.0887`$, $`\min \gamma_{\text{eff}} = -24.15`$ | GKSL ($\mathcal{N}=0$); sobreamortiguado $K>0$ ($\mathcal{N}=0$) | `AX:TAU` ($`\tau_{SE}`$ estrictamente creciente), `AX:AIC` ($`1.644\text{ bits}`$) |
| **`AX:NAF`** | Dímero Lindblad de 2 sitios | Pico $`\gamma^* = 3.30`$, ganancia $`1.79\times`$ | $\gamma = 0$; Zenón $\gamma = 100$; $\Delta = 0$ (monótona $\downarrow$) | `AX:APC` ($J = 0$ colapsa), `AX:AIC` ($`2.167\text{ bits}`$) |
| **`AX:FSW`** | Reactor disipativo 1D $B(t)$ | Ventana $[0.268, 3.732]$, $`\xi_{\text{opt}} = 0.50`$, $`B^* = 1.50`$ | $`u_1=u_2=0`$; $`\eta_{\text{acc}}=0`$; $`u_2 \ge u_{\max}`$ | `AX:ETA` ($`\sigma_{\text{diss}} = 2.75 > F_{\min}`$), `AX:APC`, `AX:AIC` ($`2.050\text{ bits}`$) |
| **`AX:MCG`** | Compuerta $(N, L)$ + ODE $A(t)$ | `T59` 100%, $`\text{FPR}_{\text{AND}}=0\%`$ vs. $\text{OR}=100\%$ | Sano ($`N \ge N_{\text{crit}}`$); sin señal ($L = 0$) | Tríada $`C_{\min}`$ vía $`\tilde{N}=N_{\max}-N`$, `AX:APC`, `AX:AIC` ($`1.237\text{ bits}`$) |

---

## Reproducibilidad

```bash
# Modo rápido CI (< 3.0 s)
python experiments/exp31_v4_axioms_toy_models.py --fast

# Modo completo (genera outlet/exp31_v4_axioms_toy_models.json y experiments/exp31_v4_axioms_toy_models.png)
python experiments/exp31_v4_axioms_toy_models.py
```
