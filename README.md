# ECIT — Teoría de Invariancia Contextual Emergente (v3)

[![Lean 4 CI](https://github.com/cjtore/ECIT/actions/workflows/lean.yml/badge.svg)](https://github.com/cjtore/ECIT/actions/workflows/lean.yml)
[![Python Experiments CI](https://github.com/cjtore/ECIT/actions/workflows/python-ci.yml/badge.svg)](https://github.com/cjtore/ECIT/actions/workflows/python-ci.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.15015350.svg)](https://doi.org/10.5281/zenodo.15015350)
[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-lightgrey.svg)](LICENSE.md)

**Autor:** César Jacinto Briatore  
**Licencia:** Creative Commons Attribution 4.0 International (CC BY 4.0)

La **Teoría de Invariancia Contextual Emergente (ECIT)** propone un marco unificado basado en la tríada recursiva **Invariancia–Contexto–Emergencia (ICE)** y el funcional de persistencia contextual $\mathcal{R}(t)$ para analizar sistemas físicos, dinámicos y epistémicos.

En su **versión 3**, el repositorio combina:
1. **Formalización verificada en Lean 4 (`v4.14.0` + Mathlib):** 28 teoremas (**T1–T28**) compilados en CI con cero `sorryAx`, cero axiomas propios y auditoría automática en [`formalization/ECIT/Audit.lean`](formalization/ECIT/Audit.lean#L19).
2. **Corpus teórico unificado en Markdown:** 9 documentos homogeneizados, incluyendo versiones enriquecidas v2.0 con derivaciones explícitas, ejemplos cuantitativos, tablas de estatus epistémico e hipervínculos verificados a Lean 4.
3. **Experimentos empíricos y numéricos reproducibles en Python:** Verificación epistémica de LLMs (**TEEA v2** sobre TruthfulQA, HaluEval y afirmaciones subdeterminadas), **Estrés Holográfico OOD + Cartografía de la Ignorancia** (`IDEA-003`) y **Prototipo Numérico Ising 2D** con $PC(I)$, disipación PCP y métrica Hessiana-Fisher $g_{ab}$ (`IDEA-005`).
4. **Pipeline de investigación automatizado (`incoming/` → CI → `outlet/`):** Procesamiento automático de paquetes `.zip`, compilación de Lean 4, validación estricta de enlaces `.md` → `.lean`, cola de investigación append-only y reportes estructurados en `outlet/latest.json` y `outlet/latest.md`.

## Navegación Rápida

- **Índice Maestro de Teoremas Lean 4 (T1–T28):** [`docs/THEOREM_INDEX.md`](docs/THEOREM_INDEX.md)
- **Especificación Formal del Núcleo ECIT:** [`SPEC_FORMAL.md`](SPEC_FORMAL.md)
- **Metodología de Investigación y Contrato `incoming/` → `outlet/`:** [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md)
- **Cola de Investigación (Append-Only):** [`research/IDEAS_QUEUE.md`](research/IDEAS_QUEUE.md) (fuente: [`research/ideas_queue.jsonl`](research/ideas_queue.jsonl))
- **Último Reporte Automático de Verificación:** [`outlet/latest.md`](outlet/latest.md)

## Estructura del Repositorio

```text
ECIT/
├── formalization/              # Formalización Lean 4 + Mathlib (T1–T25, Audit.lean)
├── theory/                     # Desarrollos teóricos en Markdown
│   ├── fuerza_energia_campo/   # Fuerza–Energía–Campo v2.0 (enlazado a T6, T12–T13, T16–T18)
│   ├── teea/                   # TEEA v2.0 y Destilación Ontológica (enlazado a T7–T11, T19–T21)
│   └── navier_stokes/          # Navier–Stokes v2.0 (enlazado a T22–T25)
├── paper/                      # Artículos fundacionales (ES / EN)
├── examples/                   # Casos aplicados (Arquímedes, simbiosis flor–colibrí)
├── experiments/                # Prototipos empíricos y numéricos en Python
│   ├── teea_prototype/         # IDEA-001: TEEA v2 (TruthfulQA, HaluEval, CV 5-fold)
│   ├── holographic_ood/        # IDEA-003: Estrés Holográfico OOD y Cartografía de la Ignorancia
│   ├── ising_pcp/              # IDEA-005: Ising 2D con PC(I), disipación PCP y métrica g_ab
│   └── r_calibration/          # IDEA-006: Calibración exacta (Langevin/Kalman) y ablación OOD de ℛ(t)
├── tests/                      # Suite automática de tests Python (pytest / unittest)
├── docs/                       # Metodología, índice de teoremas y FAQ
├── research/                   # Cola append-only de hipótesis e ideas (ideas_queue.jsonl)
├── scripts/                    # Verificador de hipervínculos, render de cola y reporte outlet
├── incoming/                   # Buzón de entrada para paquetes .zip automatizados
└── outlet/                     # Reportes automáticos (latest.json, latest.md, experiments/)
```

## Verificación Local Rápida

### Lean 4 (T1–T28)
```bash
cd formalization
lake exe cache get
lake build
```

### Tests Python y Experimentos
```bash
pip install -r requirements.txt
pytest -v tests/test_experiments.py
```

Para ejecutar experimentos reales con LLMs desde GitHub Actions sin configuración local, ir a **Actions → Run Real Python Experiments (Outlet) → Run workflow** (soporta `ollama_cpu`, `gemini` y `openai`, guardando los reportes y gráficos automáticamente en `outlet/experiments/`).

## Cómo Citar

```bibtex
@misc{briatore2025ecit,
  author       = {Briatore, C{\'e}sar Jacinto},
  title        = {Emergent Contextual Invariance Theory (ECIT): Unifying Framework for Natural Laws and Complexity},
  year         = {2025},
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.15015350},
  url          = {https://doi.org/10.5281/zenodo.15015350}
}
```
