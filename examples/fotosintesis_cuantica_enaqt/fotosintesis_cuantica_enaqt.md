---
title: "Piloto de Frontera QBP — Fotosíntesis Cuántica ENAQT (QNT-N1 → QBP → FOR-N1)"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Piloto de Frontera `QBP` — Transporte Cuántico Asistido por Entorno (`ENAQT`)

**Puente Cuántico–Biológico Wiki ICE (`IDEA-018`: `QNT-N1` + `AST-N1` → `QBP-N0..N2` → `FOR-N1`)**  
**Índice de la red:** [`ICE_WIKI_GRAPH.md`](../ICE_WIKI_GRAPH.md) · **Contrato KB auditado:** [`knowledge/wiki_ice_graph.json`](../../knowledge/wiki_ice_graph.json) · **Validación numérica:** [`exp16_enaqt_photosynthesis_pilot.py`](../../experiments/physics_batch/exp16_enaqt_photosynthesis_pilot.py)

> **Prueba del protocolo de poda de frontera:** En `knowledge/primitives.json`, la fotosíntesis clásica (`PRIM:CO2_O2_PHOTOSYNTHESIS`) es una primitiva de Estrato 0 con `stop_recursion: true`, pero declara explícitamente como condición de ruptura de frontera la **coherencia vibrónica / ENAQT en complejos antena (FMO / LH2)**. Este piloto ejecuta esa expansión controlada y la valida con `scripts/audit_ecit_kb.py --strict` (`0` errores) y simulación exacta GKSL/Lindblad.

## 1. Arquitectura del Puente `QBP` y Activación de Lentes ECIT

| Nodo | Escala / tiempo | Mecanismo cuántico-biológico | Lentes ECIT activos | Cruce Wiki ICE |
| :--- | :--- | :--- | :--- | :--- |
| **QBP-N0 · Excitón y Estado Oscuro** | $2\,\text{nm}$ / $10^{-13}\,\text{s}$ | Triángulo cromóforo simétrico (Caruso–Plenio 2009): estado oscuro $|{-}\rangle$ atrapa $50\%$ de la excitación en $\gamma=0$ | **FEC** (Hamiltoniano dipolar $`H_{\text{FMO}}`$) | Recibe fotones PAR (`AST-N1`) y dinámica abierta (`QNT-N1`) |
| **QBP-N1 · Ventana ENAQT** | $5\,\text{nm}$ / $10^{-12}\,\text{s}$ | Ventana contextual no monótona $`C_{\min}^{\text{enaqt}} < \gamma < C_{\max}^{\text{enaqt}}`$: desfasaje moderado desbloquea $|{-}\rangle$ sin congelar por Zeno | **FEC** (baño fonónico $`L_k`$) + **$\tau$** (stiffness $10^3$) | Demuestra que el entorno ruidoso actúa como $`C_{\min}`$ habilitador |
| **QBP-N2 · Centro de Reacción** | $10\,\text{nm}$ / $10^{-9}\,\text{s}$ | Captura redox irreversible ($\kappa > 0$) acoplada a fotólisis de $`\text{H}_2\text{O}`$ | **FEC** (sumidero redox) + **$\tau$** (stiffness $10^6$) | **Alimenta [`FOR-N1`](../bosque_ciclo_hidrologico/bosque_ciclo_hidrologico.md)** con eficiencia $\eta = 0.870$ |

## 2. Validación Numérica Exacta (`exp16_enaqt_photosynthesis_pilot.py`)

La evolución temporal se integra mediante el **propagador matricial exponencial exacto** $\exp(\mathcal{L}\,dt)$ sobre el superoperador de Liouville aumentado $11\times 11$ (`[vec(ρ), P_trap, P_loss]`), estable para cualquier rigidez $\gamma$, y se contrasta con la inversión exacta $9\times 9$ en estado estacionario. Resultado en modo completo (`1.22 s`) y `--fast` (`1.27 s`): **`PASS`**.

1. **Conservación exacta y verificación cruzada:** error máximo de probabilidad $`\text{Tr}(\rho)+P_{\text{trap}}+P_{\text{loss}}-1 = 1.6\times 10^{-14}`$; discrepancia frente al solucionador estacionario exacto $= 3.4\times 10^{-5}$.
2. **Ganancia ENAQT sobre transporte unitario aislado ($`C_{\min}^{\text{enaqt}}`$):**
   - Aislado unitario ($\gamma = 0$): **$\eta(0) = 0.464$** (atrapado en el estado oscuro $|{-}\rangle$).
   - Óptimo ambiental ($`\gamma_{\text{opt}} = 1.63`$): **$`\eta_{\text{opt}} = 0.870`$** (**$+40.7$ puntos porcentuales**).
3. **Cota superior por Efecto Zeno Cuántico ($`C_{\max}^{\text{enaqt}}`$):**
   - Sobredesfasaje fuerte ($\gamma = 150$): la eficiencia colapsa a **$\eta = 0.293$** ($< 50\%$ del óptimo), cerrando la ventana contextual por arriba.
4. **Ablación del centro de reacción ($\kappa = 0$):** la captura cae estrictamente a **$0.000$**.
5. **Consistencia Informacional empírica (Axioma 8 · AIC, `T39`):** **$`\mathfrak{I}_{\text{ICE}} = 2.0097\,\text{bits} \ge \log_2 3 \approx 1.585\,\text{bits}`$**.

![Piloto Frontera QBP ENAQT Fotosintesis Cuantica](../../outlet/physics_batch/figures/exp16_enaqt_photosynthesis_pilot.png)

## 3. Trazabilidad Formal en Lean 4

| Mecanismo en el Piloto `QBP` | Teorema verificado en Lean 4 |
| :--- | :--- |
| Compuerta contextual de doble borde ($`C_{\min}^{\text{enaqt}} < \gamma < C_{\max}^{\text{enaqt}}`$) | [`exists_min_context`](../../formalization/ECIT/Triad.lean#L94) (`T5`) |
| Subsunción cuántico-biológica `QNT-N1 → QBP → FOR-N1` | [`chain_length_bound`](../../formalization/ECIT/ICEChains.lean#L31), [`subsumption_chain_preserves_R`](../../formalization/ECIT/ICEChains.lean#L47) (`T29–T30`) |
| Consistencia informacional invariante de escala | [`aic_scale_invariant`](../../formalization/ECIT/InformationalConsistency.lean#L63), [`aic_lower_bound_log2_three`](../../formalization/ECIT/InformationalConsistency.lean#L88) (`T39b–T39c`) |
