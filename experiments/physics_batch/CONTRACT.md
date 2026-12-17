# Contrato Estándar del Lote de Estrés Físico ECIT (`experiments/physics_batch/`)

Este contrato define la interfaz común para que **cualquier framework o agente** (GitHub Actions, Antigravity, DeepSeek Harness, scripts locales en Python/C) pueda enchufar experimentos físicos de falsación en `cjtore/ECIT` sin pisarse ni contaminar resultados.

## 1. Semántica Estricta de Estados (`status`)

Todo experimento debe emitir **exactamente uno** de estos tres estados en `outlet/physics_batch/<experiment_id>.json`:

| Estado | Significado | Efecto en CI (`physics-stress-batch.yml`) |
| :--- | :--- | :--- |
| **`PASS`** | El código corrió sin errores y la predicción ECIT cumplió los criterios cuantitativos predefinidos. | Verde. |
| **`FALSIFIED`** | El código corrió correctamente, pero **ECIT falló en capturar el fenómeno físico**. Es la señal científica más valiosa: obliga a acotar o reformular la teoría. | Publica el diagnóstico completo en `outlet/physics_batch/SUMMARY.md` con aviso (`::warning::`), sin enmascararlo como bug de código. |
| **`ERROR`** | Fallo técnico: excepción Python, `NaN`/`Inf`, *timeout* o violación del esquema JSON. | Falla el job agregador con *traceback* completo. |

## 2. Esquema JSON Obligatorio (`schema_version: "1.0"`)

Usar `runner_base.run_standardized_experiment(...)` garantiza automáticamente este esquema, detección de `NaN`/`Inf` y captura de `traceback`:

```json
{
  "schema_version": "1.0",
  "experiment_id": "exp04_sandpile_psi",
  "title": "Nombre descriptivo del experimento",
  "ecit_mechanism": "Psi | Phi | RelationalTime | PCP | R(t)",
  "hypothesis": "Hipótesis cuantitativa previa a correr el código",
  "falsification_criterion": "Condición explícita bajo la cual el experimento devuelve FALSIFIED",
  "status": "PASS | FALSIFIED | ERROR",
  "summary": "Resumen numérico en 1–2 líneas",
  "metrics": {},
  "failure_mode": "",
  "seed": 42,
  "agent_source": "ecit-ci-batch | antigravity | deepseek-harness",
  "timestamp_utc": "2026-12-16T00:00:00Z",
  "elapsed_seconds": 1.23,
  "traceback": ""
}
```

## 3. Reglas para Multi-Agente (Antigravity, DeepSeek Harness, etc.)

1. **Aislamiento por archivo:** cada experimento vive en `experiments/physics_batch/expNN_<tema>.py` y escribe únicamente `outlet/physics_batch/expNN_<tema>.json`.
2. **No-circularidad:** el criterio de falsación (`falsification_criterion`) debe fijarse antes de ejecutar y basarse en observables físicos independientes (soluciones de referencia, leyes exactas, comparaciones a igual presupuesto de pasos).
3. **Presupuesto de cómputo en GitHub Actions:** cada experimento de la matriz corre con `timeout-minutes: 15` en `ubuntu-latest` (4 vCPU, 16 GB RAM). Debe soportar `--fast` (< 5s para `pytest`) y modo completo (< 5 min).
4. **Cómo enchufar un experimento nuevo:**
   - Crear `experiments/physics_batch/expNN_<tema>.py` usando `runner_base.py`.
   - Agregar `expNN_<tema>` a la lista `matrix.experiment` en `.github/workflows/physics-stress-batch.yml`.
   - Ejecutar `python3 experiments/physics_batch/aggregate_batch.py` para regenerar `outlet/physics_batch/SUMMARY.md`.
  

  

