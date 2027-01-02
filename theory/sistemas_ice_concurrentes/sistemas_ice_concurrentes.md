# Sistemas ICE Concurrentes, Cascadas Escalonadas y $`C_{\min}(t)`$ Dinámico

**Versión:** 1.0 (Formalización Lean 4 — Capa 19, `CompositionalICE.lean`)  
**Autor:** César Jacinto Briatore  
**Eje teórico:** Composición secuencial de compuertas contextuales $`C_{\min}^{(k)}`$, rotación dinámica de subconjuntos activos $`C_{\min}(t)`$, redes de perspectivas antagónicas (`CH:PERSPECTIVE_NETWORK`) y estabilidad cíclica por morfismo de retorno (`CH:CYCLICITY`)

---

## Resumen

Este documento extiende la teoría estructural de las Cadenas ICE ([`cadenas_ice.md`](../cadenas_ice/cadenas_ice.md)) y los axiomas secundarios de ECIT v4 ([`ecit_v4_secondary_axioms.md`](../ecit_v4_secondary_axioms.md)) hacia sistemas complejos donde el contexto mínimo $C_{\min}$ no opera como una barrera estática de una sola etapa, sino como una **cascada secuencial de compuertas conjuntivas** $`C_{\min}^{(1)}, \dots, C_{\min}^{(m)}`$, un **subconjunto activo rotatorio** $`C_{\min}(t) \subset \mathcal{C}`$ o una **arquitectura concurrente micro–meso–macro** en la que perspectivas locales antagónicas ($`E_A, E_B`$) coexisten bajo un sustrato institucional o ecosistémico compartido ($`E_{\text{sys}}`$). Todos los enunciados estructurales centrales (`T62–T67` y el puente con las Capas 17–18) están formalizados y verificados sin `sorry` en [`CompositionalICE.lean`](../../formalization/ECIT/CompositionalICE.lean), separando de forma explícita las propiedades matemáticas demostradas de las hipótesis empíricas socio-políticas que deberán someterse a falsación en la Ola 9.

---

## 1. Motivación Empírica: Lecciones de los `REFUTED` Diagnósticos (`exp41–exp43`)

La transición desde un umbral contextual $`C_{\min}`$ estático hacia una formulación composicional y dinámica surge directamente de tres resultados `REFUTED` honestos y diagnósticos obtenidos con el detector crítico congelado de ECIT sobre series históricas reales:

| Experimento | Dominio y serie real | Resultado principal | Diagnóstico estructural sobre $`C_{\min}`$ |
| :--- | :--- | :--- | :--- |
| `exp41` | COVID-19 OWID (4 países, 25 olas; hospitalización, `stringency_index`, incidencia) | `REFUTED` (`ECIT_TAU` AUROC `0.488`, `ECIT_CAL` `0.503` vs `R_t` `0.568`; surrogates invertidos `0.575–0.583 >` real) | Inversión causal por rezago clínico de 10–14 días y reacción política post-ola; saturación de escala `10x–20x` post-Ómicron sobre bandas lineales expansivas (`AX:FSW`). |
| `exp42` | COVID-19 OWID v2 (4 países, 23 olas; observables líderes `positive_rate`, tests, casos; `log1p_signed` + `FSW` móvil) | `REFUTED` (`ECIT_TAU` AUROC `0.538` > `ECIT_CAL` `0.516`, `Real - Reversed = +0.013`, pero shift circular de $`E_t`$ sube AUROC `+0.008` a `+0.039` y `AND->OR` empeora FPR `-0.023`) | Remover rezagos corrige la asimetría temporal en `AX:TAU`, pero una compuerta estática sobre niveles agregados no captura inicios de procesos de ramificación exponencial. |
| `exp43` | Aprobación presidencial EE. UU. 1953–2024 + FRED (`CPI`, `UNRATE`, `UMCSENT`; 863 meses, 19 colapsos $\ge 15$ pp) | `REFUTED` (`CSD_VAR` AUROC `0.7445` y `0.8363` en 1978–2024 vs `ECIT_TAU` `0.5366`, `ECIT_CAL` `0.4856`, `ECIT_OR` `0.4773`; `ECIT_CAL` `FPR@80 = 1.0000` vs `OR` `0.8213`) | Incompletitud causal de la tríada macroeconómica frente a choques políticos exógenos (Vietnam, Watergate, Irán-Contra, Irak/Katrina). Sin embargo, la velocidad relacional aislada `v_rel(t)` (`AX:TAU`) logra señal pre-colapso (`AUROC = 0.6474`, `stiffness_proxy = 3038.99`). |

Estos tres experimentos delimitan una diferencia estructural entre dos clases de sistemas:

1. **Sistemas físico-químicos y biofísicos con $`C_{\min}`$ estático:** en dominios regidos por leyes de conservación estacionarias y acoplamientos bi-canal cerrados (`exp11` *Dictyostelium*, `exp20` calentamiento mareal, `exp28` quimiosíntesis hidrotermal, `exp29` enjambre de neutrófilos), el conjunto de variables contextuales necesarias permanece fijo en el tiempo y una compuerta conjuntiva de una etapa (`AX:MCG`) o una ventana habitable bilateral fija (`AX:FSW`) captura fielmente la condición de emergencia.
2. **Sistemas socio-políticos, epidemiológicos e institucionales con $`C_{\min}(t)`$ escalonado y dinámico:** la tríada macroeconómica de `exp43` falló porque el contexto efectivo que gatilla un colapso de legitimidad **rota en el tiempo** (de inflación/desempleo en 1979–1982 a escándalos institucionales o conflictos bélicos en 1965–1974 y 2004–2006) y además opera mediante **filtros secuenciales**: un factor tardío (por ejemplo, una disputa electoral o un shock inflacionario) permanece latente o inoperante mientras una compuerta institucional previa esté cerrada, pero ejerce veto absoluto una vez abiertos los filtros anteriores. Aplanar esas etapas en una suma lineal o exigir acoplamiento simultáneo con un conjunto incompleto de canales produce colapso de sensibilidad (`FPR@80 = 1.0000` en `exp43`) o falsas alarmas estructurales.

---

## 2. Cascadas Secuenciales de Compuertas $`C_{\min}^{(k)}`$ (`T62–T64`)

Para modelar un embudo de decisión o habilitación por etapas, generalizamos la compuerta conjuntiva bi-canal de `AX:MCG` (`MixedConjunctiveGate.lean`) a una cascada multiplicativa de $m$ etapas obligatorias con funciones de compuerta $`g_k : \mathbb{R} \to \mathbb{R}`$ evaluadas sobre el vector de estado contextual $`c = (c_1, \dots, c_m)`$:

$$
G_{\text{cascade}}(g, c) = \prod_{k=1}^{m} g_k(c_k)
$$

Frente a esta estructura escalonada, toda aproximación lineal o aditiva plana con pesos positivos $`w_k > 0`$ toma la forma:

$$
G_{\text{flat}}(w, g, c) = \sum_{k=1}^{m} w_k \, g_k(c_k)
$$

Tres propiedades estructurales de esta arquitectura quedan demostradas formalmente en Lean 4:

- **Latencia y enmascaramiento tardío (`T62`):** en [`staged_gate_dormancy`](../../formalization/ECIT/CompositionalICE.lean#L74) se demuestra que si cualquier compuerta previa $`k < j`$ está cerrada ($`g_k(c_k) = 0`$), entonces $`G_{\text{cascade}}(g, c) = 0`$ y la salida es **estrictamente invariante** ante cualquier variación arbitraria de la variable tardía $`c_j \mapsto x`$ ($`G_{\text{cascade}}(g, c[j \mapsto x]) = G_{\text{cascade}}(g, c[j \mapsto y]) = 0`$). Esto formaliza el concepto de *variable contextual latente*: un factor que forma parte de $`C_{\min}`$ puede parecer estadísticamente irrelevante (derivada nula) durante períodos enteros únicamente porque una compuerta anterior bloquea su expresión.
- **Veto tardío y activación conjunta (`T63`):** en [`staged_gate_late_veto`](../../formalization/ECIT/CompositionalICE.lean#L102) se demuestra que, en una cascada no vacía de $`m + 1`$ etapas, aun cuando todas las compuertas previas estén abiertas ($`g_k(c_k) > 0`$ para todo $`k < m`$), el cierre de la compuerta final ($`g_m(c_m) = 0`$) colapsa la emergencia completa a `0`; recíprocamente, la apertura simultánea de todas las etapas garantiza $`G_{\text{cascade}}(g, c) > 0`$, y bajo no-negatividad ($`g_k \ge 0`$) se cumple la equivalencia exacta $`G_{\text{cascade}}(g, c) > 0 \iff \forall k,\; g_k(c_k) > 0`$.
- **Teorema de no-aplanamiento (`T64`):** en [`non_flattening_false_alarm`](../../formalization/ECIT/CompositionalICE.lean#L137) se demuestra que si todas las compuertas son no negativas ($`g_k(c_k) \ge 0`$), los pesos son estrictamente positivos ($`w_k > 0`$), existe al menos una etapa abierta ($`g_j(c_j) > 0`$) y una etapa obligatoria cerrada ($`g_i(c_i) = 0`$), entonces la cascada real es exactamente nula ($`G_{\text{cascade}} = 0`$), pero la aproximación plana asigna señal estrictamente positiva acotada inferiormente por $`w_j \, g_j(c_j) \le G_{\text{flat}}(w, g, c)`$. Aplanar una cascada escalonada en un índice aditivo genera falsas alarmas estructurales inevitables.

---

## 3. $`C_{\min}(t)`$ Dinámico y Esclavización bajo Aceleración Relacional (`AX:TAU` + `AX:FSW`)

En sistemas abiertos con múltiples canales contextuales potenciales $`\mathcal{C} = \{r_1, \dots, r_k\}`$, el subconjunto efectivamente limitante no es estático sino una función del tiempo $`C_{\min}(t) \subset \mathcal{C}`$. Dos resultados de las capas anteriores convergen aquí:

1. **Aceleración relacional y principio de esclavización (`AX:TAU`):** cuando el gradiente estructural $`\|\nabla_C I\|`$ crece abruptamente, el reloj relacional estrictamente monótono ([`relationalTime_strictMono`](../../formalization/ECIT/RelationalTime.lean#L80)) acelera el tiempo efectivo $`d\tau / dt`$ (como se observó empíricamente en `exp43`, donde `v_rel(t)` alcanzó `stiffness_proxy = 3038.99` y picos de `2.10x–5.51x` previos a crisis políticas mayores). En regímenes de separación de escalas temporales, los modos rápidos se esclavizan al canal lento que atraviesa su frontera crítica, transfiriendo el control del sistema hacia el subconjunto activo $`C_{\min}(t)`$.
2. **Sustitución contextual generalizada (`AX:FSW` + `AX:MCG`):** si el sistema cuenta con una familia finita de regímenes contextuales $`\{(S_r, G_r)\}_{r \in \mathrm{Fin}\, k}`$ —donde cada $`S_r`$ define una ventana habitable bilateral ([`bilateral_habitable_window`](../../formalization/ECIT/FECSubstitution.lean#L136)) con fuente primaria nula ($`u_1 = 0`$) y aceptor activo ($`\eta_r > 0`$), y cada $`G_r`$ define una compuerta conjuntiva mixta ([`mixed_quadrant_activation`](../../formalization/ECIT/MixedConjunctiveGate.lean#L265))— definimos la viabilidad acoplada de cada régimen como:

$$
V(S_r, G_r, \eta_r, u_2, N, L) = \mathrm{fswViability}(S_r, 0, u_2, \eta_r) \cdot G_{\text{AND}}^{(r)}(N, L)
$$

El teorema puente [`dynamic_cmin_substitution_bridge`](../../formalization/ECIT/CompositionalICE.lean#L320) demuestra tres propiedades exactas bajo una rotación temporal $`r(t) = \mathrm{active}(t)`$:

- Si en cada instante $`t \in \mathbb{N}`$ el régimen activo $`r(t)`$ opera dentro de su ventana habitable $`(u_{\min}^{(r(t))}, u_{\max}^{(r(t))})`$ y su cuadrante mixto activo $`(N_t < N_{\text{crit}}^{(r(t))} \wedge L_t > L_{\text{crit}}^{(r(t))})`$, entonces la viabilidad acoplada permanece estrictamente positiva para todo $`t`$ ($`V > 0`$ y $`G_{\text{AND}} > \theta_{\text{act}}`$), incluso con la fuente primaria canónica apagada ($`u_1 = 0`$).
- Si el régimen activo abandona su ventana habitable (`AX:FSW`: $`u_2 \le u_{\min}`$ o $`u_2 \ge u_{\max}`$), la viabilidad colapsa exactamente a `0`.
- Si el régimen activo incumple la compuerta mixta (`AX:MCG`: $`N \ge N_{\text{crit}}`$ o $`L \le L_{\text{crit}}`$), el factor de compuerta queda estrictamente por debajo del umbral de disparo $`\theta_{\text{act}}`$.

De este modo, la rotación dinámica de $`C_{\min}(t)`$ generaliza la sustitución energética de Capa 17 a la sustitución de regímenes contextuales completos.

---

## 4. Sistemas ICE Concurrentes Micro–Meso–Macro (`T65–T67`)

En sistemas complejos reales (ecosistemas, mercados regulados, instituciones democráticas, redes metabólicas), múltiples tríadas ICE operan de manera **concurrente** a través de tres escalas acopladas:

- **Nivel macro (sustrato compartido):** un contexto macro $`C_{\text{sys}}`$ con umbral crítico $`C_{\text{crit}}^{\text{sys}} > 0`$ sostiene una super-emergencia compartida $`E_{\text{sys}}(C_{\text{sys}}) \ge 0`$, con $`E_{\text{sys}}(C) = 0`$ para $`C \le C_{\text{crit}}^{\text{sys}}`$ y $`E_{\text{sys}}(C) > 0`$ para $`C > C_{\text{crit}}^{\text{sys}}`$.
- **Nivel micro (perspectivas locales antagónicas):** dos agentes, coaliciones o sub-cadenas $`A, B`$ compiten localmente por el presupuesto emergente del sustrato bajo la restricción de acoplamiento $`E_A \ge 0,\; E_B \ge 0,\; E_A + E_B \le E_{\text{sys}}(C_{\text{sys}})`$.
- **Nivel meso (acoplamiento y morfismo de retorno $\varphi$):** las interacciones institucionales o metabólicas traducen la super-emergencia de un ciclo en el contexto macro del ciclo siguiente mediante $`C^{(t+1)} = \varphi(E_{\text{sys}}(C^{(t)}))`$, o bien introducen erosión contextual que empuja $`C_{\text{sys}}`$ hacia $`C_{\text{crit}}^{\text{sys}}`$.

Esta arquitectura formaliza por primera vez en Lean 4 los dos mecanismos `CH:*` que permanecían en estatus conceptual en [`cadenas_ice.md`](../cadenas_ice/cadenas_ice.md):

1. **Coexistencia antagónica sobre sustrato compartido (`T65` — `CH:PERSPECTIVE_NETWORK`):** en [`perspective_network_antagonistic_coexistence`](../../formalization/ECIT/CompositionalICE.lean#L201) se prueba que la super-emergencia positiva ($`E_{\text{sys}}(C_{\text{sys}}) > 0`$) y la coexistencia estable de competencia suma-cero local ($`\exists E_A, E_B > 0,\; E_A + E_B = E_{\text{sys}}(C_{\text{sys}})`$) ocurren **si y solo si** $`C_{\text{sys}} > C_{\text{crit}}^{\text{sys}}`$. En la frontera de presupuesto, toda ganancia de la perspectiva $`A`$ ($`E_A < E_A'`$) impone una pérdida estricta a la perspectiva $`B`$ ($`E_B' < E_B`$), reconciliando formalmente el antagonismo suma-cero micro con la cooperación implícita que preserva el sustrato macro.
2. **Estabilidad inductiva del morfismo de retorno (`T66` — `CH:CYCLICITY`):** en [`cyclicity_return_morphism_stability`](../../formalization/ECIT/CompositionalICE.lean#L235) se prueba por inducción sobre $`t \in \mathbb{N}`$ que si existe un piso operativo $`E_{\min} > 0`$ y un umbral de regeneración $`C_{\text{next}} > C_{\text{crit}}^{\text{sys}}`$ tales que $`C \ge C_{\text{next}} \Rightarrow E_{\text{sys}}(C) \ge E_{\min}`$ y $`E \ge E_{\min} \Rightarrow \varphi(E) \ge C_{\text{next}}`$, entonces partir de $`C^{(0)} \ge C_{\text{next}}`$ garantiza persistencia cíclica indefinida: $`\forall t \in \mathbb{N},\; C^{(t)} > C_{\text{crit}}^{\text{sys}} \wedge E_{\text{sys}}(C^{(t)}) \ge E_{\min} > 0`$.
3. **Colapso del sustrato compartido (`T67`):** en [`institutional_substrate_collapse`](../../formalization/ECIT/CompositionalICE.lean#L268) se demuestra que si la erosión meso-nivel reduce el contexto compartido a $`C_{\text{sys}} \le C_{\text{crit}}^{\text{sys}}`$, entonces: (i) $`E_{\text{sys}}(C_{\text{sys}}) = 0`$; (ii) bajo todo morfismo sin generación espontánea ($`\varphi(0) \le C_{\text{crit}}^{\text{sys}}`$), el ciclo queda absorbido permanentemente en colapso ($`\forall t \in \mathbb{N},\; C^{(t)} \le C_{\text{crit}}^{\text{sys}} \wedge E_{\text{sys}}(C^{(t)}) = 0`$); y (iii) por la cota de acoplamiento $`E_A + E_B \le E_{\text{sys}}`$, **colapsan simultáneamente ambas emergencias locales antagónicas** ($`E_A = 0 \wedge E_B = 0`$). Ninguna perspectiva local sobrevive a la destrucción del sustrato compartido que habilita su competencia.

---

## 5. Tabla Canónica de Teoremas Lean 4 y Fronteras Epistémicas

### 5.1 Declaraciones Verificadas en `CompositionalICE.lean` (Capa 19)

Todas las declaraciones siguientes compilan con `lake build`, están auditadas en [`Audit.lean`](../../formalization/ECIT/Audit.lean) con `0 sorryAx` y dependen únicamente de los axiomas estándar de Lean (`[propext, Classical.choice, Quot.sound]`):

| ID | Declaración Lean 4 | Ubicación exacta | Mecanismo / Puente | Propiedad formal demostrada |
| :---: | :--- | :--- | :---: | :--- |
| `T62` | [`staged_gate_dormancy`](../../formalization/ECIT/CompositionalICE.lean#L74) | `CompositionalICE.lean#L74` | Cascada $`C_{\min}^{(k)}`$ | Cierre de etapa previa $`k < j`$ anula `stagedCascade` y vuelve la salida estrictamente invariante ante variaciones de $`c_j`$. |
| `T63` | [`staged_gate_late_veto`](../../formalization/ECIT/CompositionalICE.lean#L102) | `CompositionalICE.lean#L102` | Cascada $`C_{\min}^{(k)}`$ | Veto de la etapa final colapsa la salida a `0` aun con etapas previas abiertas; bajo $`g_k \ge 0`$, $`G_{\text{cascade}} > 0 \iff \forall k,\, g_k > 0`$. |
| `T64` | [`non_flattening_false_alarm`](../../formalization/ECIT/CompositionalICE.lean#L137) | `CompositionalICE.lean#L137` | No-aplanamiento | Toda suma ponderada `flatGate` ($`w_k > 0`$) produce señal positiva ($`\ge w_j g_j(c_j) > 0`$) cuando una etapa obligatoria está cerrada ($`G_{\text{cascade}} = 0`$). |
| `T65` | [`perspective_network_antagonistic_coexistence`](../../formalization/ECIT/CompositionalICE.lean#L201) | `CompositionalICE.lean#L201` | `CH:PERSPECTIVE_NETWORK` | Coexistencia de competencia suma-cero local ($`E_A + E_B = E_{\text{sys}}`$) con $`E_{\text{sys}} > 0`$ si y solo si $`C_{\text{sys}} > C_{\text{crit}}^{\text{sys}}`$. |
| `T66` | [`cyclicity_return_morphism_stability`](../../formalization/ECIT/CompositionalICE.lean#L235) | `CompositionalICE.lean#L235` | `CH:CYCLICITY` | Inducción sobre $`t \in \mathbb{N}`$: un morfismo de retorno regenerativo mantiene $`C^{(t)} > C_{\text{crit}}^{\text{sys}}`$ y $`E_{\text{sys}}(C^{(t)}) \ge E_{\min} > 0`$ para todo ciclo. |
| `T67` | [`institutional_substrate_collapse`](../../formalization/ECIT/CompositionalICE.lean#L268) | `CompositionalICE.lean#L268` | `CH:PERSPECTIVE_NETWORK` + `CH:CYCLICITY` | Erosión $`C_{\text{sys}} \le C_{\text{crit}}^{\text{sys}}`$ anula $`E_{\text{sys}}`$, rompe el ciclo bajo $`\varphi(0) \le C_{\text{crit}}^{\text{sys}}`$ y colapsa simultáneamente $`E_A = 0 \wedge E_B = 0`$. |
| Puente | [`dynamic_cmin_substitution_bridge`](../../formalization/ECIT/CompositionalICE.lean#L320) | `CompositionalICE.lean#L320` | `AX:FSW` + `AX:MCG` | La rotación temporal de regímenes activos $`C_{\min}(t)`$ preserva viabilidad estricta bajo $`u_1 = 0`$ mientras el régimen activo permanezca en su ventana `AX:FSW` y cuadrante `AX:MCG`. |

### 5.2 Fronteras Epistémicas Honestas

Para mantener rigor metodológico y evitar sobreafirmaciones sociológicas:

1. **Alcance estrictamente estructural de los teoremas Lean 4:** `T62–T67` y [`dynamic_cmin_substitution_bridge`](../../formalization/ECIT/CompositionalICE.lean#L320) demuestran relaciones matemáticas exactas dadas las hipótesis explícitas de umbral, no-negatividad, restricción de presupuesto y regeneración cíclica. No demuestran por sí solos que una sociedad, democracia o mercado particular satisfaga dichas hipótesis en un período histórico dado.
2. **Estatus empírico pendiente:** la pertinencia empírica de modelar crisis políticas o epidemiológicas como cascadas $`C_{\min}^{(k)}`$ o sistemas micro–meso–macro sigue siendo una **hipótesis científica falsable**, no un hecho validado. Los `REFUTED` de `exp41–exp43` refutaron únicamente el detector congelado estático; validar la extensión composicional exige experimentos nuevos con datos fuera de muestra y ablaciones negativas estrictas.
3. **Limitación determinista del modelo base:** `T66` y `T67` formalizan dinámica determinista en tiempo discreto; la presencia de choques estocásticos exógenos, retardos distribuidos no-markovianos (`AX:NZM`) o presupuestos elásticos con deuda temporal requerirá extensiones probabilísticas adicionales.

---

## 6. Predicciones Falsables y Diseño de la Batería Ad-Hoc (Ola 9)

Para someter la teoría composicional a falsación empírica y computacional sin circularidad, se propone la batería de tres experimentos independientes de la **Ola 9**:

1. **Experimento 9A — Toy Model de Cascada Escalonada ($`T62–T64`$):**
   - *Diseño:* sistema dinámico sintético de 3 etapas acopladas en cascada ($`g_1 \cdot g_2 \cdot g_3`$) con ruido observacional y perturbaciones independientes en la variable tardía $`c_3`$.
   - *Predicción falsable:* la sensibilidad empírica respecto de $`c_3`$ debe permanecer compatible con cero mientras $`g_1 = 0`$ (`T62`), saltar abruptamente al abrirse $`g_1, g_2 > 0`$ (`T63`), y todo detector aditivo calibrado (`G_flat`) debe exhibir tasa de falsas alarmas estrictamente superior al detector en cascada cuando una etapa obligatoria falla (`T64`).
   - *Ablación negativa:* permutar el orden temporal de las compuertas o reemplazar el producto por suma ponderada debe destruir la separación de FPR.

2. **Experimento 9B — Simulación Multi-Agente Micro–Meso–Macro ($`T65–T67`$):**
   - *Diseño:* población de agentes divididos en dos coaliciones antagónicas ($`A, B`$) que compiten por recursos en un sustrato compartido con dinámica cíclica $`C^{(t+1)} = \varphi(E_{\text{sys}}^{(t)}) - \delta_{\text{meso}}`$, variando la tasa de erosión meso-nivel $`\delta_{\text{meso}}`$.
   - *Predicción falsable:* por debajo del umbral de erosión crítica se observa coexistencia persistente con correlación negativa local entre $`E_A`$ y $`E_B`$ (`T65–T66`); al cruzar $`C_{\text{sys}} \le C_{\text{crit}}^{\text{sys}}`$, ambos indicadores locales deben colapsar simultáneamente junto con $`E_{\text{sys}}`$ (`T67`), incluso si una coalición maximiza su captura relativa inmediatamente antes del colapso.
   - *Ablación negativa:* desconectar el morfismo de retorno ($\varphi = \text{const}$) o eliminar la cota de acoplamiento $`E_A + E_B \le E_{\text{sys}}`$ debe eliminar el colapso simultáneo.

3. **Experimento 9C — Validación Empírica Real de $`C_{\min}(t)`$ Dinámico (Re-test Longitudinal):**
   - *Diseño:* benchmark walk-forward estrictamente causal sobre series socio-políticas reales ampliadas con canales exógenos no macroeconómicos (p. ej., índice de incertidumbre política `EPU`, polarización legislativa o intensidad de conflictos/escándalos junto a inflación/desempleo) y selector dinámico de régimen activo $`C_{\min}(t)`$ acoplado a `AX:TAU`.
   - *Predicción falsable:* a diferencia del detector estático refutado en `exp43` (`AUROC = 0.5366`), el detector composicional dinámico debe superar en walk-forward tanto al detector congelado como al baseline univariado `CSD_VAR`, manteniendo degradación significativa bajo ablación de desplazamiento circular de $`E_t`$ y bajo aplanamiento aditivo (`T64`). Si no supera a `CSD_VAR` o falla las ablaciones de surrogates, la hipótesis composicional socio-política deberá declararse honestamente `REFUTED`.
