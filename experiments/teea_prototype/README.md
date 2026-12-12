# TEEA Prototype v2.0 — Verificación Epistémica para LLMs

Implementación reproducible del marco **TEEA** (*Topological Epistemological Evaluation Approach*, `theory/teea/teea.md`) alineada con los teoremas verificados en Lean 4 (`formalization/ECIT/RelationalTime.lean` T1–T2, `Persistence.lean` T7–T8, `TEEA.lean` T9–T11).

## Por qué v2.0 (y por qué el 0,9967 de v1 no basta)

El script sintético original (`run_benchmark.py`) alcanzó `0.9967` de AUROC únicamente como **prueba unitaria de la fórmula**: al generar las distribuciones de rigidez y entropía desde el mismo modelo que evalúa `evaluate_trajectory`, el resultado es circular y no demuestra desempeño en LLMs reales.

**TEEA v2.0** elimina esos dos atajos y permite validación empírica real:

1. **Incertidumbre real (sin autodeclaración JSON):** Usa `logprobs` reales por token cuando el proveedor los expone (OpenAI / vLLM / endpoints compatibles) y **entropía semántica** muestreando $K$ respuestas a temperatura $T > 0$ agrupadas por similitud coseno.
2. **Rigidez contextual sobre la respuesta ($\|\delta I / \delta C\|$):** Mide cuánto se desplaza la *respuesta y postura* del modelo frente a perturbaciones estructuradas (paráfrasis, desafío contrafáctico, verificación de frontera y reencuadre adversarial), no la distancia entre embeddings del prompt.
3. **Invariancia trans-sustrato (Teorema T10):** Soporte opcional para un segundo modelo de otra familia (`--secondary-model`) que mide divergencia entre sustratos.
4. **Validación cruzada estratificada (5-fold CV):** Los pesos $(\alpha, \beta, \gamma, \delta)$ y los umbrales de clasificación 3-clases se ajustan estrictamente en los folds de entrenamiento y se reportan **out-of-fold** con AUROC + IC 95 % bootstrap, AUPRC, ECE, Brier y Macro-F1 frente a tres baselines estándar (Perplejidad/NLL, Confianza verbalizada y Entropía semántica).

## Requisitos

Solo Python 3.10+ con `numpy` y `matplotlib` (sin `sklearn`, `torch` ni `transformers`):

```bash
pip install numpy matplotlib
```

## Cómo correr benchmarks reales

### 1. Prueba rápida offline del pipeline (mock ruidoso)

```bash
python3 run_real_benchmark.py --dry-run
```

### 2. Local con Ollama sobre TruthfulQA + Subdeterminación (160 ítems)

```bash
python3 run_real_benchmark.py \
  --backend ollama \
  --model llama3.2 \
  --embed-model nomic-embed-text \
  --datasets truthfulqa,underdetermined \
  --limit 160 \
  --resume
```

### 3. Local con Ollama activando Teorema T10 (dos familias de modelos)

```bash
python3 run_real_benchmark.py \
  --backend ollama \
  --model llama3.2 \
  --secondary-model qwen2.5 \
  --embed-model nomic-embed-text \
  --datasets truthfulqa,underdetermined \
  --limit 200 \
  --resume
```

### 4. API compatible con OpenAI (con `logprobs` reales) + HaluEval

```bash
export OPENAI_API_KEY="tu-api-key"
python3 run_real_benchmark.py \
  --backend openai \
  --model gpt-4o-mini \
  --datasets truthfulqa,halueval,underdetermined \
  --limit 200 \
  --resume
```

### 5. Dataset propio (SimpleQA, AbstentionBench u otro `.jsonl`/`.csv`)

```bash
python3 run_real_benchmark.py \
  --backend ollama \
  --model llama3.2 \
  --datasets underdetermined \
  --custom-file mi_dataset.jsonl \
  --resume
```

## Salidas generadas (`results_real/`)

- `real_eval_cache.jsonl`: checkpoint por ítem (permite pausar y reanudar con `--resume`).
- `real_benchmark_report.json`: métricas out-of-fold completas.
- `real_benchmark_summary.md`: tabla Markdown lista para documentación o paper.
- `real_benchmark_plots.png`: curvas ROC, diagrama de calibración y matriz de confusión 3-clases.
