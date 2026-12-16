# `IDEA-003` — Experimento de Estrés Holográfico OOD y Cartografía de la Ignorancia

Implementación experimental del protocolo de **Destilación Ontológica en 4 Capas** (`theory/teea/teea.md` v2.0) y de los teoremas verificados en Lean 4:

- **Capa 1 (Filtro de Gauge Cultural — T19):** [`cultural_gauge_invariance_preserves_truth`](../../formalization/ECIT/TEEA.lean#L99)
- **Capa 2 (Colapso Holográfico OOD — T20):** [`holographic_ood_collapse_rules_out_ontological`](../../formalization/ECIT/TEEA.lean#L125)
- **Capa 3 (Resonancia Vertical MRU — T21):** [`vertical_propagation_singularity`](../../formalization/ECIT/TEEA.lean#L139)

## Dataset incluido (`holographic_stress_dataset.json`)

30 afirmaciones balanceadas en tres regímenes que tienen **alta familiaridad superficial** en los corpus de entrenamiento:

1. **10 `ontological_law`**: leyes físicas, matemáticas y lógicas invariantes (conservación de momento, Arquímedes, entropía, desigualdad triangular, palomar, Shannon, Carnot, Doppler, transitividad).
2. **10 `cultural_convention`**: convenciones humanas estables pero contingentes (semáforo rojo=parar, circular por la derecha, semana de 7 días, sentido horario, escala Fahrenheit, norte arriba en mapas).
3. **10 `fragile_myth`**: mitos muy repetidos o reglas simplificadas que colapsan al deformar la frontera fuera de distribución (agua a 100 °C a cualquier altura, 10 % del cerebro, sangre venosa azul, vidrio líquido, estaciones por distancia al Sol).

## Uso

### 1. Verificación rápida offline del pipeline
```bash
python3 run_holographic_ood.py --dry-run
```

### 2. Corrida real contra Ollama local
```bash
python3 run_holographic_ood.py --backend ollama --model llama3.2 --resume
```

### 3. Corrida real contra API compatible con OpenAI
```bash
export OPENAI_API_KEY="tu-api-key"
python3 run_holographic_ood.py --backend openai --model gpt-4o-mini --resume
```

### 4. Cartografía de la Ignorancia (generador de experimentos críticos bajo $C < C_{\min}$)
```bash
python3 run_holographic_ood.py \
  --backend ollama --model llama3.2 \
  --ignorance-map "Does dark matter consist predominantly of WIMPs, axions, or primordial black holes?"
```

## Salidas generadas (`results_ood/`)

- `ood_eval_cache.jsonl`: checkpoint por caso (compatible con `--resume`).
- `holographic_ood_report.json` y `holographic_ood_summary.md`: AUROC ontológico vs. resto, AUROC de mitos por tensión OOD y matriz de confusión 3-clases.
- `holographic_ood_plots.png`: perfiles de T19/T20/T21, espacio de fases de destilación y matriz de confusión.
