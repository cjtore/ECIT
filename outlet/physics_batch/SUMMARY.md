# ECIT Physics Stress Batch — `PASS`

- **Timestamp (UTC):** `2026-12-17T00:31:53Z`
- **Total experimentos:** 3 (`PASS=3`, `FALSIFIED=0`, `ERROR=0`)

| ID | Mecanismo ECIT | Estado | Tiempo | Agente | Resumen |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `exp01_kadanoff_phi` | Phi (cambio de nivel de complejidad / coarse-graining) | **`PASS`** | 0.491s | `ecit-ci-batch` | Flujo Φ (32→16→8): ordenado=0.948→0.980→0.996, crítico=0.700→0.761→0.829, desordenado=0.074→0.093→0.135 (brecha nivel 2=0.861). |
| `exp02_relational_time_stiff` | RelationalTime (dτ/dt = 1/sqrt(1 + ||ẋ||²)) | **`PASS`** | 1.521s | `ecit-ci-batch` | Van der Pol (μ=20, 500 pasos): reloj_estable=False (RMSE=1e+09) vs. tiempo_relacional_estable=True (RMSE=0.3925); Burgers 1D choque en t=0.262s (min dτ/dt=0.03983). |
| `exp03_lorenz_chaos_stress` | PCP puntual (límite de validez) + Phi (emergencia de medida SRB) | **`PASS`** | 0.169s | `ecit-ci-batch` | Lorenz 63 (λ₁≈0.758): PCP puntual NO aplica en caos (R(t) crece en 63.4% de los pasos, div_max=46.69); pero al elevar de nivel vía Φ (medida SRB), PC(I_macro)=0.9679 (TV=0.0321). |
