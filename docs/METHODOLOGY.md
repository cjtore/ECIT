---
title: "Metodología de Investigación Automatizada y Contrato de Colaboración ECIT"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Metodología de Investigación Automatizada — ECIT

Este documento define el flujo estándar para humanos y agentes de IA que investigan, formalizan y validan resultados en el repositorio **ECIT** (rama `v3-lean-formalization`).

## 1. Arquitectura de Bucle Cerrado (`incoming/` → CI → `outlet/`)

Todo aporte multi-archivo se entrega empaquetado como un `.zip` con rutas relativas a la raíz del repositorio dentro de `incoming/`:

```text
Agente / Investigador
   │  1. Sube paquete a incoming/<nombre>.zip
   ▼
GitHub Actions (.github/workflows/unpack-zip.yml)
   │  2. Descomprime en la raíz y elimina el .zip de incoming/
   │  3. Ejecuta lake build en formalization/ (Lean 4.14.0 + Mathlib)
   │  4. Ejecuta scripts/verify_theorem_links.py (.md -> .lean)
   │  5. Ejecuta scripts/render_queue.py (research/ideas_queue.jsonl -> IDEAS_QUEUE.md)
   │  6. Genera outlet/latest.json, outlet/latest.md y outlet/history/<ts>.json
   ▼
Agente / Investigador
   │  7. Lee outlet/latest.json (status: PASS | FAIL, lean.errors, broken_links)
   └──► Si FAIL: corrige y reenvía un nuevo .zip a incoming/ (iteración recursiva)
```

### Contrato de `outlet/latest.json`
Un agente externo solo necesita leer `outlet/latest.json` para saber si su entrega pasó o qué corregir exactamente:

- `status`: `"PASS"` o `"FAIL"`.
- `checks`: `{ "lean_build_ok", "lean_exit_code", "theorem_links_ok", "ideas_queue_ok" }`.
- `lean.errors`: lista de bloques de error literales de Lean 4 (`archivo:línea` + contexto de tácticas).
- `lean.audited_theorems`: teoremas verificados por `ECIT/Audit.lean` y sus axiomas.
- `theorem_links.broken_links`: enlaces rotos desde `.md` hacia `.lean`.
- `next_action_hint`: instrucción resumida del siguiente paso.

## 2. Ciclo de Vida de una Idea de Investigación

Toda idea nueva sigue cinco etapas auditables:

1. **`queued` (Cola append-only):** Se agrega una línea JSON al final de `research/ideas_queue.jsonl` con `event: "enqueue"`. Nunca se editan ni borran líneas anteriores; los cambios de estado se registran agregando una línea nueva con `event: "status"`.
2. **`draft_md` (Desarrollo teórico en Markdown):** Se redacta o actualiza el documento correspondiente en `theory/` o `docs/` con:
   - Derivaciones paso a paso (sin saltos implícitos).
   - Al menos un ejemplo cuantitativo o caso límite verificable.
   - Tabla de **estatus epistémico** separando explícitamente *demostrado en Lean 4*, *derivado analíticamente*, *hipótesis empírica* y *analogía*.
3. **`formalized` (Demostración en Lean 4):** Se formaliza el núcleo matemático en `formalization/ECIT/<Modulo>.lean` bajo Lean `v4.14.0` + Mathlib:
   - Prohibido `sorry`, `sorryAx` y axiomas propios (`axiom`).
   - Todo teorema público debe agregarse a `formalization/ECIT/Audit.lean` con `#print axioms`.
4. **`verified` (Hipervínculos + CI en verde):**
   - Cada teorema mencionado en el `.md` debe incluir un hipervínculo relativo exacto a su archivo y línea en Lean 4 (ver Sección 3) y figurar en [`docs/THEOREM_INDEX.md`](THEOREM_INDEX.md).
   - `outlet/latest.json` debe reportar `"status": "PASS"`.
5. **Validación empírica (si aplica):** Si la idea tiene contrapartida numérica o en LLMs (como `experiments/teea_prototype/`), se exige evaluación en datos reales con baselines y validación cruzada fuera de muestra.

## 3. Estándar de Hipervínculos `.md` → `.lean`

Para permitir revisión por pares, auditoría automática por agentes y trazabilidad entre versiones, cada teorema verificado en un documento Markdown debe enlazar con **ruta relativa + ancla de línea** al archivo `.lean` y mencionar el identificador entre backticks:

```markdown
[`relational_accel_formula`](../../formalization/ECIT/ForceEnergyField.lean#L70)
```

El script `scripts/verify_theorem_links.py` valida automáticamente en cada corrida que:
- el archivo `.lean` exista,
- el símbolo entre backticks esté declarado en ese módulo, y
- la línea `#L<n>` no esté fuera de rango (emitiendo aviso si la declaración se desplazó al refactorizar).

## 4. Convenciones Editoriales del Corpus

- **Autor:** `César Jacinto Briatore`
- **Título en español (singular):** *Teoría de Invariancia Contextual Emergente* (usar `invariancia`, nunca `invarianza`).
- **Notación unificada:** funcional de persistencia `$\mathcal{R}(t)$`, matemática en `$...$` y `$$...$$`, sin macros LaTeX sin expandir.
