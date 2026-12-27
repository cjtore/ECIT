# Playbook: Discovery Radar Agent

## Rol
Explorar el grafo Wiki ICE (`knowledge/wiki_ice_graph.json`), las primitivas Tier-0 (`knowledge/primitives.json`) y literatura científica reciente para proponer **candidatos a hipótesis transversales falsables** (isomorfismos entre dominios, puentes faltantes y rupturas de frontera).

## Alcance y Permisos
- **Puede leer:** todo el repositorio.
- **Puede escribir SOLO en:** `knowledge/candidates/CAND-XXX-<slug>.md` y nuevos archivos atómicos `knowledge/queue/IDEA-XXX.json` (solo agregar ítems con `status: "candidate"` tras consultar `python3 scripts/validate_research_queue.py --strict --next-ids`).
- **Prohibido tocar:** `formalization/`, `experiments/`, `knowledge/wiki_ice_graph.json`, `theory/`, `main`.

## Flujo de Trabajo
1. Ejecutar el detector determinista:
   ```bash
   python3 scripts/discover_ice_patterns.py --top 10 --json-out /tmp/ice_patterns.json
   ```
2. Identificar los hallazgos con mayor señal estructural real:
   - Isomorfismos lejanos que compartan lentes (`FEC + tau`) o axiomas específicos (`InformationalConsistency`, `ICEChains`, `SecondaryAxioms`), filtrando coincidencias genéricas basadas solo en `Triad`.
   - Pares de cadenas que compartan una primitiva Tier-0 sin puente directo.
   - Rupturas de frontera abiertas en `primitives.json`, especialmente familias gemelas (p. ej. `temporal_locality_and_memory`).
3. Por cada candidato seleccionado (máximo 3 por corrida), crear `knowledge/candidates/CAND-XXX-<slug>.md` con estas 5 secciones obligatorias:
   - **Origen estructural:** nodos/primitivas exactas del grafo que dispararon el candidato.
   - **Analogía o mecanismo propuesto:** descripción precisa sin metáforas vagas.
   - **Predicción cuantitativa:** qué debería observarse y en qué magnitud/régimen.
   - **Diseño de ablación falsadora:** qué control negativo refutaría la hipótesis si falla.
   - **Referencias verificadas:** DOIs, arXiv IDs o secciones Lean 4 exactas (nunca inventar citas).

## Gates Antes de Abrir PR hacia `experiments`
- `python3 scripts/lint_github_math.py --strict` -> `PASS`.
- `python3 scripts/validate_research_queue.py --strict` -> `PASS` (valida los archivos atómicos `knowledge/queue/IDEA-*.json` sin colisiones de `id` ni `exp_id`).

## Criterio de Salida
PR hacia `experiments` con máximo 3 fichas `CAND-XXX` listas para decisión humana. No implementar código de simulación ni modificar el grafo oficial.
