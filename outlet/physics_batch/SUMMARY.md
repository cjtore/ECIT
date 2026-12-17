# ECIT Physics Stress Batch — `PASS`

- **Timestamp (UTC):** `2026-12-17T03:09:33Z`
- **Total experimentos:** 4 (`PASS=4`, `FALSIFIED=0`, `ERROR=0`)

| ID | Mecanismo ECIT | Estado | Tiempo | Agente | Resumen |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `exp01_kadanoff_phi` | Phi (cambio de nivel de complejidad / coarse-graining) | **`PASS`** | 0.456s | `ecit-ci-batch` | Flujo Φ (32→16→8): ordenado=0.948→0.980→0.996, crítico=0.700→0.761→0.829, desordenado=0.074→0.093→0.135 (brecha nivel 2=0.861). |
| `exp02_relational_time_stiff` | RelationalTime (dτ/dt = 1/sqrt(1 + ||ẋ||²)) | **`PASS`** | 1.047s | `ecit-ci-batch` | Van der Pol (μ=20, 500 pasos): reloj_estable=False (RMSE=1e+09) vs. tiempo_relacional_estable=True (RMSE=0.3925); Burgers 1D choque en t=0.262s (min dτ/dt=0.03983). |
| `exp03_lorenz_chaos_stress` | PCP puntual (límite de validez) + Phi (emergencia de medida SRB) | **`PASS`** | 0.232s | `ecit-ci-batch` | Lorenz 63 (λ₁≈0.758): PCP puntual NO aplica en caos (R(t) crece en 63.4% de los pasos, div_max=46.69); pero al elevar de nivel vía Φ (medida SRB), PC(I_macro)=0.9679 (TV=0.0321). |
| `exp04_context_order_increment` | Incremento Contextual (C_min + parámetro de orden Ω = 1 - S/S_max, T31a) | **`PASS`** | 0.188s | `ecit-ci-batch` | Percolación 2D (L=32, p_c=0.5927): E(0.40)=0.00 → E(0.78)=1.00; Ω salta +0.701 (0.298 → 0.999) con pico dΩ/dp en p̂=0.59. |
