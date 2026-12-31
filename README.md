# ECIT — Teoría de Invariancia Contextual Emergente (v3)

[![Lean 4 CI](https://github.com/cjtore/ECIT/actions/workflows/lean.yml/badge.svg)](https://github.com/cjtore/ECIT/actions/workflows/lean.yml)
[![Python Experiments CI](https://github.com/cjtore/ECIT/actions/workflows/python-ci.yml/badge.svg)](https://github.com/cjtore/ECIT/actions/workflows/python-ci.yml)
[![Physics Stress Batch](https://github.com/cjtore/ECIT/actions/workflows/physics-stress-batch.yml/badge.svg)](https://github.com/cjtore/ECIT/actions/workflows/physics-stress-batch.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.15015350.svg)](https://doi.org/10.5281/zenodo.15015350)
[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-lightgrey.svg)](LICENSE.md)

**Autor:** César Jacinto Briatore  
**Licencia:** Creative Commons Attribution 4.0 International (CC BY 4.0)

La **Teoría de Invariancia Contextual Emergente (ECIT)** propone un marco unificado basado en la tríada recursiva **Invariancia–Contexto–Emergencia (ICE)** y el funcional de costo relacional / persistencia contextual $\mathcal{R}(t)$ para analizar sistemas físicos, dinámicos y epistémicos.

En su **versión 3**, el repositorio funciona como un **entorno abierto de verificación y falsación científica** que integra:
1. **Formalización verificada en Lean 4 (`v4.14.0` + Mathlib):** 39 teoremas (**T1–T39**) en 14 capas, compilados en CI con cero `sorryAx`, cero axiomas propios y auditoría automática en [`formalization/ECIT/Audit.lean`](formalization/ECIT/Audit.lean#L19).
2. **Corpus teórico unificado en Markdown:** 10 documentos homogeneizados —incluyendo ediciones enriquecidas v2.0 de *Fuerza–Energía–Campo*, *TEEA* (Destilación Ontológica) y *Navier–Stokes*— con hipervínculos `.md` → `.lean` validados automáticamente.
3. **Validación numérica y batería física de falsación por lotes:** Simulación Ising 2D (`IDEA-005`), calibración exacta sin parámetros libres de $(\alpha, \beta, \gamma)$ en Langevin/Onsager–Machlup y Kalman–Bucy más ablación OOD en Kuramoto (`IDEA-006`), y lote paralelo multi-agente (`IDEA-007`) estresando $\Phi$ (Kadanoff), tiempo relacional $\tau$ (Van der Pol rígido / Burgers 1D) y límites en caos determinista (Lorenz 63).
4. **Experimentos epistémicos en LLMs:** **TEEA v2** (`IDEA-001`) y **Estrés Holográfico OOD + Cartografía de la Ignorancia** (`IDEA-003`), ejecutables directamente desde GitHub Actions.
5. **Pipeline automatizado y contrato multi-agente (`incoming/` → CI → `outlet/`):** Procesamiento automático de paquetes `.zip`, cola de investigación *append-only* y reportes estructurados en `outlet/latest.md` y `outlet/physics_batch/SUMMARY.md`, listo para recibir experimentos de múltiples frameworks (GitHub Actions, Antigravity, DeepSeek Harness, etc.).

## Mapa de versiones: Paper Zenodo vs. ECIT v4

El paper fundacional publicado en Zenodo corresponde a la línea base **v3 (Capas 1–14)**; la extensión abierta **ECIT v4** en este repositorio (`main`) añade **4 nuevas capas formales en Lean 4 (Capas 15–18)** promovidas tras validación bi-dominio y auditoría adversarial, junto con el grafo bipartito de experimentos y falsaciones documentadas:

| Dimensión | Paper Zenodo ([`10.5281/zenodo.15015350`](https://doi.org/10.5281/zenodo.15015350), v3) | Extensión abierta ECIT v4 (`main`) | Referencia |
| :--- | :--- | :--- | :--- |
| **Capas y teoremas Lean 4** | Capas 1–14 (`T1–T39`) | Capas 1–18 (**+Capas 15–18**, `T40–T61`) | [`docs/ECIT_V4_ADDENDUM.md`](docs/ECIT_V4_ADDENDUM.md) |
| **Auditoría de axiomas** | `61` declaraciones (`0 sorryAx`, `0` custom) | **`95` declaraciones** (`0 sorryAx`, `0` custom) | [`formalization/ECIT/Audit.lean`](formalization/ECIT/Audit.lean) |
| **Base experimental y grafo** | Prototipos iniciales (`IDEA-001`–`IDEA-007`) | **22 experimentos auditados**, `94` aristas, `orphans=0` | [`docs/ECIT_MECHANISM_GRAPH.md`](docs/ECIT_MECHANISM_GRAPH.md) |
| **Axiomas promovidos / métricas** | Núcleo v3 + `AX:AIC` heredado AM–GM | `AX:NZM`, `AX:NAF`, `AX:FSW`, `AX:MCG` + `AX:AIC` adimensional y arco empírico TEEA/T10 | [`theory/ecit_v4_secondary_axioms.md`](theory/ecit_v4_secondary_axioms.md) · [`docs/ECIT_V4_ADDENDUM.md`](docs/ECIT_V4_ADDENDUM.md) |

> Ver detalles completos, separación epistémica (teoremas formales, simulaciones calibradas, evaluaciones en LLMs locales reales y proxies refutados) y guía de citación en **[`docs/ECIT_V4_ADDENDUM.md`](docs/ECIT_V4_ADDENDUM.md)**.

## Navegación Rápida

- **Roadmap Estratégico ECIT v4 y Tablero de Olas Paralelas:** [`docs/ECIT_V4_ROADMAP.md`](docs/ECIT_V4_ROADMAP.md)
- **Inventario Científico Moderno y Mapa Epistémico (ECIT v4):** [`docs/ECIT_SCIENTIFIC_LANDSCAPE.md`](docs/ECIT_SCIENTIFIC_LANDSCAPE.md)
- **Índice Maestro de Teoremas Lean 4 (T1–T39):** [`docs/THEOREM_INDEX.md`](docs/THEOREM_INDEX.md)
- **Especificación Formal del Núcleo ECIT:** [`SPEC_FORMAL.md`](SPEC_FORMAL.md) (anexos: [`docs/SPEC_EXTENSION_IDEA008.md`](docs/SPEC_EXTENSION_IDEA008.md), [`docs/SPEC_EXTENSION_CAPA11.md`](docs/SPEC_EXTENSION_CAPA11.md))
- **Tablero de la Batería Física de Falsación:** [`outlet/physics_batch/SUMMARY.md`](outlet/physics_batch/SUMMARY.md)
- **Contrato Estándar Multi-Agente (`PASS` / `FALSIFIED` / `ERROR`):** [`experiments/physics_batch/CONTRACT.md`](experiments/physics_batch/CONTRACT.md)
- **Metodología de Investigación (`incoming/` → `outlet/`):** [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md)
- **Notas Epistemológicas y Fronteras Críticas (alcance formal y falsaciones):** [`docs/epistemological_notes/README.md`](docs/epistemological_notes/README.md)
- **Wiki ICE (Grafo de 7 Cadenas Acopladas, $10^{-11}$ a $10^{11}\,\text{m}$):** [`examples/ICE_WIKI_GRAPH.md`](examples/ICE_WIKI_GRAPH.md)
- **Base de Conocimiento Automatizable y Auditor (`knowledge/`):** [`docs/ECIT_KB_AUTOMATION_SPEC.md`](docs/ECIT_KB_AUTOMATION_SPEC.md)
- **Protocolo TEEA de Descubrimiento Asistido por Espacio Latente:** [`docs/TEEA_LATENT_DISCOVERY_PROTOCOL.md`](docs/TEEA_LATENT_DISCOVERY_PROTOCOL.md)
- **Cola de Investigación (Append-Only):** [`research/IDEAS_QUEUE.md`](research/IDEAS_QUEUE.md) (fuente: [`research/ideas_queue.jsonl`](research/ideas_queue.jsonl))
- **Último Reporte Automático de Verificación:** [`outlet/latest.md`](outlet/latest.md)

## Estructura del Repositorio

```text
ECIT/
├── formalization/              # Formalización Lean 4 + Mathlib (T1–T39, 14 capas, Audit.lean)
├── theory/                     # Desarrollos teóricos en Markdown
│   ├── ecit_v4_secondary_axioms.md  # Axiomas secundarios ECIT v4 (Capas 15–18, T40–T61)
│   ├── fuerza_energia_campo/   # Fuerza–Energía–Campo v2.0 (T6, T12–T13, T16–T18)
│   ├── teea/                   # TEEA v2.0 y Destilación Ontológica (T7–T11, T19–T21)
│   ├── navier_stokes/          # Navier–Stokes v2.1 (T22–T25, T33)
│   ├── incremento_contextual/  # Incremento Contextual v1.0 (T31, sin Θ primitivo)
│   ├── cadenas_ice/            # Cadenas ICE v1.0 (T29–T30, finitud y subsunción)
│   └── tiempo_relacional/      # Tiempo Relacional v2.0 (RelationalTime.lean, T36, T38)
├── paper/                      # Artículos fundacionales (ES / EN)
├── examples/                   # Wiki ICE (7 cadenas acopladas QNT → QBP/HYD ↔ FOR/BIO/DIC ← AST)
├── knowledge/                  # Esquema JSON, primitivas Tier-0 y grafo machine-readable
├── experiments/                # Prototipos empíricos y numéricos reproducibles
│   ├── teea_prototype/         # IDEA-001: TEEA v2 (TruthfulQA, HaluEval, CV 5-fold)
│   ├── holographic_ood/        # IDEA-003: Estrés Holográfico OOD y Cartografía de la Ignorancia
│   ├── ising_pcp/              # IDEA-005: Ising 2D con PC(I), disipación PCP y métrica g_ab
│   ├── r_calibration/          # IDEA-006: Calibración exacta (Langevin/Kalman) y ablación OOD de ℛ(t)
│   └── physics_batch/          # IDEA-007: Lote físico multi-agente (Kadanoff Φ, Van der Pol τ, Lorenz 63)
├── tests/                      # Suite automática de tests Python (pytest / unittest)
├── docs/                       # Metodología, índice de teoremas y notas epistemológicas
├── research/                   # Cola append-only de hipótesis e ideas (ideas_queue.jsonl)
├── scripts/                    # Verificador de hipervínculos, render de cola y reporte outlet
├── incoming/                   # Buzón de entrada para paquetes .zip automatizados
└── outlet/                     # Reportes automáticos (latest.md, experiments/, physics_batch/)
```

## Verificación Local y Ejecución en GitHub Actions

### Lean 4 (T1–T39)
```bash
cd formalization
lake exe cache get
lake build
```

### Tests Python y Batería Física
```bash
pip install -r requirements.txt
pytest -v tests/test_experiments.py
```

Desde la pestaña **Actions** en GitHub podés disparar manualmente:
- **Physics Stress Batch (Multi-Agent Outlet):** ejecuta la matriz paralela de experimentos físicos y publica `outlet/physics_batch/SUMMARY.md`.
- **Run Real Python Experiments (Outlet):** ejecuta `IDEA-001` y `IDEA-003` con modelos reales (`ollama_cpu`, `gemini` u `openai`) y guarda resultados en `outlet/experiments/`.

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
