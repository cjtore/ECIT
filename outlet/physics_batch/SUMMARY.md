# ECIT Physics Stress Batch — `FALSIFIED_DETECTED`

- **Timestamp (UTC):** `2026-12-18T11:36:39Z`
- **Total experimentos:** 9 (`PASS=6`, `FALSIFIED=3`, `ERROR=0`)

| ID | Mecanismo ECIT | Estado | Tiempo | Agente | Resumen |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `exp01_kadanoff_phi` | Phi (cambio de nivel de complejidad / coarse-graining) | **`PASS`** | 0.184s | `ecit-ci-batch` | Flujo Φ (32→16→8): ordenado=0.947→0.980→0.996, crítico=0.714→0.772→0.844, desordenado=0.073→0.089→0.131 (brecha nivel 2=0.865). |
| `exp02_relational_time_stiff` | RelationalTime (dτ/dt = 1/sqrt(1 + ||ẋ||²)) | **`PASS`** | 0.71s | `ecit-ci-batch` | Van der Pol (μ=20, 500 pasos): reloj_estable=False (RMSE=1e+09) vs. tiempo_relacional_estable=True (RMSE=0.3925); Burgers 1D choque en t=0.262s (min dτ/dt=0.03992). |
| `exp03_lorenz_chaos_stress` | PCP puntual (límite de validez) + Phi (emergencia de medida SRB) | **`PASS`** | 0.105s | `ecit-ci-batch` | Lorenz 63 (λ₁≈0.758): PCP puntual NO aplica en caos (R(t) crece en 63.6% de los pasos, div_max=46.69); pero al elevar de nivel vía Φ (medida SRB), PC(I_macro)=0.9518 (TV=0.0482). |
| `exp04_context_order_increment` | Incremento Contextual (C_min + parámetro de orden Ω = 1 - S/S_max, T31a) | **`PASS`** | 0.059s | `ecit-ci-batch` | Percolación 2D (L=24, p_c=0.5927): E(0.40)=0.00 → E(0.78)=1.00; Ω salta +0.667 (0.331 → 0.998) con pico dΩ/dp en p̂=0.50. |
| `exp05_ising_fss` | PCP (-(ℛ')²) + Tiempo Relacional (dτ/dT) + Métrica Fisher g_ab | **`FALSIFIED`** | 4.527s | `antigravity` | Ising 2D FSS L=[16, 24, 32] (3 seeds): T̂c(PCP, L=32)=2.3308 (err=0.0616 < 0.0852), T̂c(χ)=2.3380, ν̂(PCP)=2.2122 vs ν=1; min(dτ/dT): 0.241→0.197. |
| `exp06_ns2d_pseudospectral` | Tiempo Relacional dτ/dt (T23) + Coarse-Graining Espectral Φ_k | **`FALSIFIED`** | 2.115s | `antigravity` | NS2D seudoespectral (N=64, ν∈{1e-3,5e-4,1e-4}): ρ_s(dτ/dt, 2νP)=-1.0000..-0.9999; brecha persistencia Φ_k (C_low - C_high)=0.469..0.471; Z_low retención > Z_high en 1/3 viscosidades. |
| `exp07_spin_glass_adversarial` | PCP (dℛ/dt ≤ 0) + Proyección Macroscópica Φ (solapamiento q_EA) | **`FALSIFIED`** | 3.745s | `antigravity` | Vidrio EA 2D (L=[16, 24], quench+anneal): PCP puntual ROTO con 19.1% de pasos Δℛ_micro>0 (umbral ≤5%); proyección Φ(q_EA) registra 38.0% violaciones (rescate parcial/insuficiente); control ferromagnético=0.0%. |
| `exp08_percolation_3d_ice` | Incremento Contextual (Ω, T31a) + Cadenas ICE / Subsunción 2×2×2 (T29–T30) | **`PASS`** | 0.763s | `antigravity` | Percolación 3D (L=16, p_c=0.3116): E(0.20)=0.00 → E(0.45)=1.00; Ω salta +0.821 con pico dΩ/dp en p̂=0.340; subsunción ICE k=['k=2', 'k=3'] verificada (gap≥0.900). |
| `exp09_hydration_multiscale_chain` | Subsunción ICE (T30), umbrales C_min (T5/T31) y descarga de tensión R_n(t) vía Φ/Ψ | **`PASS`** | 4.18s | `ecit-ci-batch` | Cadena ICE Hidratación Global (400d): transiciones=379 nubes, 21 riegos, 767 escorrentías; descarga Ψ_4 ΔR_4=-0.370; estabilización N6→N2 R_2(max)=0.65 vs ablado=1.11 (-41.1%). |

## Diagnóstico de Falsaciones y Errores

### `exp05_ising_fss` (`FALSIFIED`)
- **Modo de fallo:** Fallo FSS: invariants=True, pcp_converges=False (err 0.0852->0.0616), pcp_tracks_chi=True (gap=0.0071), tau_deepens=True.

### `exp06_ns2d_pseudospectral` (`FALSIFIED`)
- **Modo de fallo:** Fallo NS2D: t23_bounds=True, energy_stable=True, monotonic_dtau_vs_diss=True (rhos=[-1.0, -0.99994, -1.0]), coarse_beats_fine=False (gaps=[0.4708, 0.4695, 0.4686]).

### `exp07_spin_glass_adversarial` (`FALSIFIED`)
- **Modo de fallo:** Ruptura esperada de PCP puntual en régimen vidrioso frustrado (±J): promedio 19.1% pasos con Δℛ_micro>0 por activación térmica sobre barreras metaestables. Proyección Φ(q_EA): violaciones=38.0% (phi_rescues_macro=False).

