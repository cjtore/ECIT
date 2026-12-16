# `outlet/experiments/` — Resultados Automáticos de Experimentos Python

Esta carpeta recibe automáticamente los reportes reales generados por el workflow `.github/workflows/run-experiments.yml`:

- **`outlet/experiments/teea_v2_real/`** (`IDEA-001`): `real_benchmark_report.json`, `real_benchmark_summary.md` y `real_benchmark_plots.png` sobre TruthfulQA, HaluEval y afirmaciones subdeterminadas.
- **`outlet/experiments/holographic_ood/`** (`IDEA-003`): `holographic_ood_report.json`, `holographic_ood_summary.md` y `holographic_ood_plots.png` sobre los 30 casos de estrés holográfico OOD.

Cada ejecución se dispara desde **GitHub → Actions → Run Real Python Experiments → Run workflow** eligiendo proveedor (`gemini`, `openai` u `ollama_cpu`), modelo y tamaño de muestra (`limit`).
