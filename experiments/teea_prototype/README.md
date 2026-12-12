# Prototipo TEEA — Verificación Epistémica para LLMs (Fase 2)

Implementación reproducible del **Enfoque de Evaluación Epistemológica Topológica (TEEA)** (`theory/teea/teea.md`), conectada con los teoremas verificados en Lean 4 (`formalization/ECIT/Persistence.lean`, `RelationalTime.lean` y `TEEA.lean`).

## Archivos

- `teea_engine.py` — Motor de cálculo de $\mathcal{R}_{\text{epist}}(t)$, tiempo relacional $\tau(t)$, clasificador en 3 regímenes (*true*, *false*, *underdetermined*) y cliente `OllamaTEEAClient` sin dependencias externas.
- `run_benchmark.py` — Benchmark reproducible ($N = 600$ afirmaciones con ruido solapado en 4 clases) comparando TEEA completo frente a *baselines* de una sola métrica (solo perplejidad, solo rigidez) y ablaciones ($\alpha=0$, $\beta=0$).
- `run_live_ollama.py` — Script listo para auditar afirmaciones reales contra un servidor local de **Ollama**.
- `results/benchmark_summary.json` y `results/teea_benchmark_results.png` — Resultados y gráfico del estudio de ablación.

## Ejecución rápida

```bash
# 1. Reproducir benchmark y ablación (requiere numpy y matplotlib)
python3 experiments/teea_prototype/run_benchmark.py

# 2. Probar en vivo contra Ollama local
python3 experiments/teea_prototype/run_live_ollama.py --model llama3.2
```
