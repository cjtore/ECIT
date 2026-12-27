# ECIT Physics Stress Batch — `FALSIFIED_DETECTED`

- **Timestamp (UTC):** `2026-12-27T14:36:32Z`
- **Total experimentos:** 15 (`PASS=10`, `FALSIFIED=5`, `ERROR=0`)

| ID | Mecanismo ECIT | Estado | Tiempo | Agente | Resumen |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `exp01_kadanoff_phi` | Phi (cambio de nivel de complejidad / coarse-graining) | **`PASS`** | 0.294s | `ecit-ci-batch` | Flujo Φ (32→16→8): ordenado=0.947→0.980→0.996, crítico=0.714→0.772→0.844, desordenado=0.073→0.089→0.131 (brecha nivel 2=0.865). |
| `exp02_relational_time_stiff` | RelationalTime (dτ/dt = 1/sqrt(1 + ||ẋ||²)) | **`PASS`** | 0.953s | `ecit-ci-batch` | Van der Pol (μ=20, 500 pasos): reloj_estable=False (RMSE=1e+09) vs. tiempo_relacional_estable=True (RMSE=0.3925); Burgers 1D choque en t=0.262s (min dτ/dt=0.03992). |
| `exp03_lorenz_chaos_stress` | PCP puntual (límite de validez) + Phi (emergencia de medida SRB) | **`PASS`** | 0.098s | `ecit-ci-batch` | Lorenz 63 (λ₁≈0.758): PCP puntual NO aplica en caos (R(t) crece en 63.6% de los pasos, div_max=46.69); pero al elevar de nivel vía Φ (medida SRB), PC(I_macro)=0.9518 (TV=0.0482). |
| `exp04_context_order_increment` | Incremento Contextual (C_min + parámetro de orden Ω = 1 - S/S_max, T31a) | **`PASS`** | 0.078s | `ecit-ci-batch` | Percolación 2D (L=24, p_c=0.5927): E(0.40)=0.00 → E(0.78)=1.00; Ω salta +0.667 (0.331 → 0.998) con pico dΩ/dp en p̂=0.50. |
| `exp05_ising_fss` | PCP (-(ℛ')²) + Tiempo Relacional (dτ/dT) + Métrica Fisher g_ab | **`FALSIFIED`** | 4.858s | `antigravity` | Ising 2D FSS L=[16, 24, 32] (3 seeds): T̂c(PCP, L=32)=2.3308 (err=0.0616 < 0.0852), T̂c(χ)=2.3380, ν̂(PCP)=2.2122 vs ν=1; min(dτ/dT): 0.241→0.197. |
| `exp06_ns2d_pseudospectral` | Tiempo Relacional dτ/dt (T23) + Coarse-Graining Espectral Φ_k | **`FALSIFIED`** | 1.887s | `antigravity` | NS2D seudoespectral (N=64, ν∈{1e-3,5e-4,1e-4}): ρ_s(dτ/dt, 2νP)=-1.0000..-0.9999; brecha persistencia Φ_k (C_low - C_high)=0.469..0.471; Z_low retención > Z_high en 1/3 viscosidades. |
| `exp07_spin_glass_adversarial` | PCP (dℛ/dt ≤ 0) + Proyección Macroscópica Φ (solapamiento q_EA) | **`FALSIFIED`** | 1.177s | `antigravity` | Vidrio EA 2D (L=[16, 24], quench+anneal): PCP puntual ROTO con 19.1% de pasos Δℛ_micro>0 (umbral ≤5%); proyección Φ(q_EA) registra 38.0% violaciones (rescate parcial/insuficiente); control ferromagnético=0.0%. |
| `exp08_percolation_3d_ice` | Incremento Contextual (Ω, T31a) + Cadenas ICE / Subsunción 2×2×2 (T29–T30) | **`PASS`** | 1.953s | `antigravity` | Percolación 3D (L=16, p_c=0.3116): E(0.20)=0.00 → E(0.45)=1.00; Ω salta +0.821 con pico dΩ/dp en p̂=0.340; subsunción ICE k=['k=2', 'k=3'] verificada (gap≥0.900). |
| `exp09_hydration_multiscale_chain` | Subsunción ICE (T30), umbrales C_min (T5/T31) y descarga de tensión R_n(t) vía Φ/Ψ | **`PASS`** | 3.31s | `ecit-ci-batch` | Cadena ICE Hidratación Global (400d): transiciones=379 nubes, 21 riegos, 767 escorrentías; descarga Ψ_4 ΔR_4=-0.370; estabilización N6→N2 R_2(max)=0.65 vs ablado=1.11 (-41.1%). |
| `exp10_quorum_biofilm_chain` | Compuerta hídrica C_min^hyd (HYD-N2→BIO-N1, T5), crecimiento AAS (T37) y sinergia AIC (T39) | **`PASS`** | 2.439s | `ecit-ci-batch` | Wiki ICE Biofilm↔Agua (240h): ablación QS/EPS ΔB=0.456 (acoplado=0.72 vs planctónico=0.27); compuerta seca C_min^hyd M_dry=0.0000; salto cooperativo ΔM*=0.818; retención hídrica θ_min=0.162 vs 0.137; AIC triádico=3.900 bits (nulo p95=1.074, excess=2.826, p=0.0050, triadic=True). |
| `exp11_dictyostelium_multiscale` | Doble compuerta C_min (HYD-N2 hídrico + BIO-N0 inanición, T5), Keller-Segel y sinergia AIC (T39) | **`FALSIFIED`** | 2.836s | `ecit-ci-batch` | Wiki ICE Dictyostelium (48 celdas, 1600 pasos): contraste=5.03 vs ablado=1.04; esporas ΔS=0.875 (acoplado=0.88 vs ablado=0.00); controles seco=1.04 y alimentado=1.04; AIC triádico=0.773 bits (nulo p95=0.959, excess=0.000, p=0.1692, triadic=False). |
| `exp12_photosynthesis_forest_tipping` | Cruce multi-cadena C_min^germ (T5), capacidad contextual K(C) AAS (T37) y sinergia AIC (T39) | **`FALSIFIED`** | 0.946s | `ecit-ci-batch` | Wiki ICE Bosque↔Agua (2555d): ablación ΔF=0.610 (acoplado=0.69 vs ablado=0.08); histéresis max ΔF=0.398 en P_ext∈[3.706, 3.894]; apagado estricto C_min^germ (1126d, G_max=0.0); AIC triádico=1.436 bits (nulo p95=1.105, excess=0.332, p=0.0199, triadic=False). |
| `exp14_sun_earth_moon_hub` | Forzamiento macro C_min^hab (AST-N0→HYD-N1), día/noche y estaciones (AST-N1/N2→HYD/FOR) y mareas (AST-N3→HYD-N2/BIO) | **`PASS`** | 0.855s | `ecit-ci-batch` | Wiki ICE Sol–Tierra–Luna: T_surf(1 AU)=287.58 K (HYD-N1 activo); estaciones ΔQ=333.3 W/m² vs ε=0° (0.00); mareas 1.84 m vs sin Luna 0.58 m (-68.5%, intermareal 0.22→0.00); diagnóstico AIC triádico=0.030 bits (nulo p95=0.026, excess=0.005, p=0.0149, triadic=False). |
| `exp15_quantum_lindblad_darwinism` | Einselección de Lindblad (QNT-N1), meseta de objetividad por Darwinismo Cuántico (QNT-N2) y localización conformacional tipo Zeno/Hund (QNT-N3 → HYD-N0) | **`PASS`** | 1.471s | `ecit-ci-batch` | Wiki ICE Cuántico QNT (IDEA-017): cross-check Hilbert 2^7 err=4.4e-16 bits; Lindblad |ρ01|=0.0002 vs unitario 0.50 (max ΔC_rel=-4.5e-09); Darwinismo R_0.05=12.0 (aislado 0.0), meseta=1.0000 bits; localización → HYD-N0 min⟨σz⟩=0.824 vs unitario -1.000; AIC=2.265 bits ≥ 1.585. |
| `exp16_enaqt_photosynthesis_pilot` | Ventana contextual no monótona C_min^enaqt < γ < C_max^enaqt (Lindblad + Zeno) puenteando QNT-N1 con fotosíntesis FOR-N1 | **`PASS`** | 1.173s | `ecit-ci-batch` | Piloto Frontera QBP/ENAQT (IDEA-018, QNT-N1→FOR-N1): η(γ=0)=0.464 → η_opt(γ=1.63)=0.870 (+40.7 pp) → Zeno(γ=150)=0.293; sin RC (κ=0)=0.000; cons_err=4.4e-14; AIC=2.011 bits. |

## Diagnóstico de Falsaciones y Errores

### `exp05_ising_fss` (`FALSIFIED`)
- **Modo de fallo:** Fallo FSS: invariants=True, pcp_converges=False (err 0.0852->0.0616), pcp_tracks_chi=True (gap=0.0071), tau_deepens=True.

### `exp06_ns2d_pseudospectral` (`FALSIFIED`)
- **Modo de fallo:** Fallo NS2D: t23_bounds=True, energy_stable=True, monotonic_dtau_vs_diss=True (rhos=[-1.0, -0.99994, -1.0]), coarse_beats_fine=False (gaps=[0.4708, 0.4695, 0.4686]).

### `exp07_spin_glass_adversarial` (`FALSIFIED`)
- **Modo de fallo:** Ruptura esperada de PCP puntual en régimen vidrioso frustrado (±J): promedio 19.1% pasos con Δℛ_micro>0 por activación térmica sobre barreras metaestables. Proyección Φ(q_EA): violaciones=38.0% (phi_rescues_macro=False).

### `exp11_dictyostelium_multiscale` (`FALSIFIED`)
- **Modo de fallo:** ablation=True, dry_gate=True, fed_control=True, aic=False

### `exp12_photosynthesis_forest_tipping` (`FALSIFIED`)
- **Modo de fallo:** ablation=True, hysteresis=True, cmin_gate=True, aic=False

