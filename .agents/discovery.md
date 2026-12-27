# Playbook: Discovery Radar Agent

## Rol
Explorar el grafo Wiki ICE (`knowledge/wiki_ice_graph.json`), las primitivas Tier-0 (`knowledge/primitives.json`), el catálogo de mecanismos (`knowledge/mechanisms_catalog.json`), las auditorías teóricas (`knowledge/audits/*_theory_audit.json`) y las salidas empíricas (`outlet/exp*.json` y `outlet/physics_batch/exp*.json`) para proponer **candidatos a hipótesis transversales falsables** (isomorfismos entre dominios, gemelos empíricos, puentes faltantes y rupturas de frontera).

## Alcance y Permisos
- **Puede leer:** todo el repositorio.
- **Puede escribir SOLO en:** `knowledge/candidates/CAND-XXX-<slug>.md` y nuevos archivos atómicos `knowledge/queue/IDEA-XXX.json` (solo agregar ítems con `status: "candidate"` tras consultar `python3 scripts/validate_research_queue.py --strict --next-ids`).
- **Prohibido tocar:** `formalization/`, `experiments/`, `knowledge/wiki_ice_graph.json`, `theory/`, `main`.

## Flujo de Trabajo
1. Ejecutar el detector determinista v2 (sin dependencias externas, `< 2 s`):
   ```bash
   python3 scripts/discover_ice_patterns.py --top 10 --strict
   python3 scripts/discover_ice_patterns.py --top 10 --json --out artifacts/ice_patterns.json
   ```
   (Para inspección directa en stdout usar `--json` sin `--out`. El modo `--strict` valida que no existan JSON/auditorías corruptos y que el control positivo interno `exp16` ↔ `exp22` siga emergiendo naturalmente en el top 5.)
2. Revisar las tres salidas principales de descubrimiento v2:
   - **Isomorfismos estructurales Wiki ICE ponderados por IDF:** similitud Jaccard/coseno ponderada por IDF sobre primitivas Tier-0, rol `feedback`, módulos Lean, lentes (`FEC` / `tau`) y motivos mecanísticos, junto al overlap bruto para transparencia.
   - **Cross-Domain Empirical Twins:** pares de experimentos de **dominios distintos** con mayor similitud de firma empírica normalizada (perfil de veredictos de mecanismos ponderado por IDF + rasgos cuantitativos extraídos de `outlet/*.json`: acoplamiento triádico `AX:AIC`, óptimo no-monótono tipo `AX:NAF`, memoria/histéresis o no-Markovianidad, colapso en ablación negativa y calibración/discriminación AUROC/ECE). Verifica el control positivo interno `exp16_enaqt_photosynthesis_pilot` ↔ `exp22_stochastic_resonance_neural` sin hardcodearlo.
   - **Research Opportunity Leads (`IDEA-029+`):** ranking determinista que combina (a) mecanismos candidatos validados en 1 solo dominio que necesitan un 2do dominio independiente para calificar a Lean 4 (p. ej. `MECH-CAND-005`, `MECH-CAND-006`), (b) mecanismos en alta tensión (`VALIDATED` + `REFINED`/`DISMISSED`), y (c) pares de primitivas Tier-0 sin puente ni experimento cruzado auditado.
3. Complementar con brechas de escala (espaciales/temporales) y rupturas de frontera abiertas en `primitives.json`, especialmente familias gemelas (p. ej. `temporal_locality_and_memory`).
4. Por cada candidato seleccionado (máximo 3 por corrida), crear `knowledge/candidates/CAND-XXX-<slug>.md` con estas 5 secciones obligatorias:
   - **Origen estructural:** nodos/primitivas exactas del grafo o leads/twins que dispararon el candidato.
   - **Analogía o mecanismo propuesto:** descripción precisa sin metáforas vagas.
   - **Predicción cuantitativa:** qué debería observarse y en qué magnitud/régimen.
   - **Diseño de ablación falsadora:** qué control negativo refutaría la hipótesis si falla.
   - **Referencias verificadas:** DOIs, arXiv IDs o secciones Lean 4 exactas (nunca inventar citas).

## Gates Antes de Abrir PR hacia `experiments`
- `python3 scripts/discover_ice_patterns.py --top 10 --strict` -> `PASS`.
- `python3 scripts/lint_github_math.py --strict` -> `PASS`.
- `python3 scripts/validate_research_queue.py --strict` -> `PASS` (valida los archivos atómicos `knowledge/queue/IDEA-*.json` sin colisiones de `id` ni `exp_id`).

## Criterio de Salida
PR hacia `experiments` con máximo 3 fichas `CAND-XXX` listas para decisión humana. No implementar código de simulación ni modificar el grafo oficial.
