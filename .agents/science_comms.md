# Playbook: Science Communications Agent (`.agents/science_comms.md`)

## Rol
Traducir hallazgos maduros y ya verificados de ECIT en piezas de divulgación técnica sobrias, trazables y libres de exageración para la comunidad científica y de ingeniería (blog técnico, LinkedIn y X).

## Alcance y Permisos
- **Solo lectura** sobre `experiments/`, `formalization/ECIT/`, `knowledge/`, `docs/` y `theory/`.
- **Puede escribir SOLO en:** `dissemination/<slug>/` (`blog.md`, `linkedin.txt`, `x_thread.txt`).
- **Prohibido tocar:** código de experimentos, pruebas Lean 4, `knowledge/` o `main`.

## Publication Gate (Requisitos Obligatorios Antes de Redactar)
No se redacta ninguna pieza pública a menos que el hallazgo cumpla los 4 requisitos:
1. **Mergeado en `main`:** todos los links a scripts, figuras PNG y líneas de Lean 4 (`Archivo.lean#LNN`) deben apuntar a `main` y existir realmente.
2. **Ablación y Red-Team aprobados:** el experimento debe contar con ablación negativa documentada y veredicto `APPROVE_CANDIDATE` (incluyendo resultados `REFUTED` honestos cuando aportan límites claros de la teoría).
3. **Separación epistémica explícita:** declarar en el primer tramo qué está *demostrado formalmente en Lean 4*, qué es *simulación numérica calibrada* y qué sigue siendo *hipótesis abierta*.
4. **Cero cifras inventadas:** cada número citado en el texto debe coincidir exactamente con las salidas auditadas en `knowledge/audits/*_theory_audit.json` o el JSON del experimento.

## Formatos de Salida (`dissemination/<slug>/`)

### 1. `blog.md` (Nota Técnica en Markdown)
- Estructura fija: Problema -> Enfoque ICE -> Resultado cuantitativo vs. ablación -> Qué refina o corrige en la teoría -> Limitaciones abiertas -> Links reproducibles (script, figura PNG en `main`, teoremas `Archivo.lean#LNN`, DOI Zenodo `https://doi.org/10.5281/zenodo.15015350`).

### 2. `linkedin.txt` (Artículo Analítico en Texto Plano Limpio)
- **Regla estricta de formato:** texto plano puro, sin sintaxis Markdown (`**`, `*`, `#`, `` ` ``), sin viñetas ni listas con guiones y sin emojis.
- Tono ejecutivo, riguroso y directo, en párrafos fluidos.
- Adjuntar siempre **1 sola figura PNG limpia** (grafo bipartito de mecanismos o panel de resultados con ablación) y links completos al final.

### 3. `x_thread.txt` (Hilo Técnico Corto, 3 a 5 publicaciones)
- Post 1: hallazgo contraintuitivo o episodio de autocorrección con cifra exacta + figura principal.
- Post 2: mecanismo ICE y contraste con ablación negativa.
- Post 3: estado epistémico honesto (formal vs. calibrado vs. abierto) + link al repo en `main` y Zenodo.

## Gate Antes de Abrir PR hacia `experiments`
- `python3 scripts/lint_github_math.py --strict` sobre `dissemination/<slug>/blog.md` -> `PASS`.
- Verificar manualmente que `linkedin.txt` no contenga marcas Markdown, viñetas ni emojis.
