---
title: "Macro-Hub Astronómico Sol–Tierra–Luna (AST-N0..N3) → Vida Terrestre"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Macro-Hub Astronómico Sol–Tierra–Luna (`AST-N0`–`AST-N3`) → Hidratación y Vida Terrestre

**Macro-Hub Wiki ICE (`IDEA-016` → `IDEA-011`, `IDEA-012`, `IDEA-014`)**  
**Índice de la red:** [`ICE_WIKI_GRAPH.md`](../ICE_WIKI_GRAPH.md) · **Cadenas alimentadas:** [`hidratacion_global.md`](../hidratacion_global/hidratacion_global.md), [`bosque_ciclo_hidrologico.md`](../bosque_ciclo_hidrologico/bosque_ciclo_hidrologico.md), [`biofilm_quorum_sensing.md`](../biofilm_quorum_sensing/biofilm_quorum_sensing.md) · **Validación numérica:** [`exp14_sun_earth_moon_hub.py`](../../experiments/physics_batch/exp14_sun_earth_moon_hub.py)

## 1. Arquitectura de Eslabones Astronómicos y Salidas hacia la Biosfera

| Nodo | Escala física | Mecanismo orbital / cinético | Umbral $`C_{\min}`$ / parámetro SI | Salida Wiki hacia cadenas terrestres |
| :--- | :--- | :--- | :--- | :--- |
| **AST-N0 · Radiación y Zona Habitable** | $1\,\text{AU} = 1.496\times 10^{11}\,\text{m}$ | Equilibrio radiativo Stefan–Boltzmann + efecto invernadero ($+33\,\text{K}$) | $`S_0 = 1361\,\text{W/m}^2`$, $`\alpha_B = 0.30`$ $`\implies T_{\text{surf}} = 287.6\,\text{K} \in [273.15, 373.15]\,\text{K}`$ | **Habilita [`HYD-N1`](../hidratacion_global/hidratacion_global.md)** (ventana estable de agua líquida) |
| **AST-N1 · Rotación Terrestre** | $`P_{\text{rot}} = 24.0\,\text{h}`$ | Ángulo horario solar $\omega(t)$ y altura $\sin h$ | Ciclo día/noche regular (sin acoplamiento de marea sincrónico) | **Alimenta [`FOR-N1`](../bosque_ciclo_hidrologico/bosque_ciclo_hidrologico.md)** (PAR diurno) y [`HYD-N5`](../hidratacion_global/hidratacion_global.md) |
| **AST-N2 · Traslación y Oblicuidad** | $`P_{\text{orb}} = 365.25\,\text{d}`$ | Declinación solar $\delta(t)$ gobernada por $\varepsilon = 23.44^\circ$ | Amplitud estacional $\Delta Q = 333.3\,\text{W/m}^2$ a $|\phi| = 38^\circ$ | **Alimenta [`HYD-N3/N5`](../hidratacion_global/hidratacion_global.md)** (deshielo/lluvias) y [`FOR-N3`](../bosque_ciclo_hidrologico/bosque_ciclo_hidrologico.md) |
| **AST-N3 · Órbita Lunar y Mareas** | $`P_{\text{syn}} = 29.53\,\text{d}`$ | Superposición armónica $`M_2`$ ($12.42\,\text{h}$) + $`S_2`$ ($12.00\,\text{h}$) | Batido mareas vivas/muertas ($14.77\,\text{d}$), rango $1.84\,\text{m}$ | **Alimenta [`HYD-N2`](../hidratacion_global/hidratacion_global.md)** y ecosistemas intermareales ([`BIO`](../biofilm_quorum_sensing/biofilm_quorum_sensing.md)) |

## 2. Validación Numérica y Pruebas de Ablación Orbital (`exp14_sun_earth_moon_hub.py`)

El experimento evalúa las ecuaciones exactas SI del sistema Sol–Tierra–Luna (latitud templada de referencia $\phi = -38^\circ$) y somete cada mecanismo a ablación contrafáctica. Resultado en modo completo (`0.81 s`) y `--fast` (`0.81 s`): **`PASS`**.

1. **Ablación orbital de zona habitable (`AST-N0 → HYD-N1`):**
   - A $r = 1.0\,\text{AU}$: **$`T_{\text{surf}} = 287.58\,\text{K}`$** (agua líquida activa).
   - A $r = 1.60\,\text{AU}$: **$234.26\,\text{K} < 273.15\,\text{K}$** (congelación global); a $r = 0.55\,\text{AU}$: **$376.27\,\text{K} > 373.15\,\text{K}$** (ebullición).
2. **Ablación de oblicuidad axial (`AST-N2 → HYD-N5 / FOR-N3`):**
   - Con $\varepsilon = 23.44^\circ$: amplitud estacional de insolación media diaria **$\Delta Q = 333.31\,\text{W/m}^2$**.
   - Con $\varepsilon = 0^\circ$: **$\Delta Q = 0.00\,\text{W/m}^2$** (colapso total de las estaciones).
3. **Ablación lunar y compuerta intermareal (`AST-N3 → HYD-N2 / BIO`):**
   - Sistema Tierra–Luna ($`M_2 + S_2`$): rango mareal **$1.84\,\text{m}$**, mojando periódicamente la cota intermareal $z = 0.45\,\text{m}$ un **$21.63\%$** del ciclo sinódico.
   - Sin Luna ($`A_{M2} = 0`$, solo marea solar $`S_2`$): el rango cae a **$0.58\,\text{m}$** (**$-68.48\%$**) y la fracción húmeda en $z = 0.45\,\text{m}$ colapsa estrictamente a **$0.00\%$**.
4. **Consistencia Informacional empírica (Axioma 8 · AIC, `T39`):**
   - Sobre los tres canales de forzamiento astronómico (diurno, estacional y mareal) se midió **$`\mathfrak{I}_{\text{ICE}} = 9.0505\,\text{bits} \ge \log_2 3 \approx 1.585\,\text{bits}`$**.

![Macro-Hub Astronomico Sol-Tierra-Luna Wiki ICE](../../outlet/physics_batch/figures/exp14_sun_earth_moon_hub.png)

## 3. Trazabilidad Formal en Lean 4

| Mecanismo en el Macro-Hub | Teorema verificado en Lean 4 |
| :--- | :--- |
| Compuertas habilitadoras $`C_{\min}^{\text{hab}}`$ (`AST-N0 → HYD-N1`) e intermareal (`AST-N3 → HYD-N2`) | [`exists_min_context`](../../formalization/ECIT/Triad.lean#L94) (`T5`) |
| Subsunción jerárquica entre escalas astronómicas e hidrológicas | [`chain_length_bound`](../../formalization/ECIT/ICEChains.lean#L31), [`subsumption_chain_preserves_R`](../../formalization/ECIT/ICEChains.lean#L47) (`T29–T30`) |
| Invariancia de escala y sinergia informacional de $`\mathfrak{I}_{\text{ICE}}`$ | [`aic_scale_invariant`](../../formalization/ECIT/InformationalConsistency.lean#L63), [`aic_lower_bound_log2_three`](../../formalization/ECIT/InformationalConsistency.lean#L88), [`aic_scalar_strictly_positive`](../../formalization/ECIT/InformationalConsistency.lean#L104) (`T39b–T39d`) |
