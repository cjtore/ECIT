# Playbook: Lean 4 Proof Agent

## Rol
Formalizar nuevas definiciones, teoremas o extensiones axiomáticas de ECIT en Lean 4 (por ejemplo, operadores contextuales con memoria no-markoviana o nuevas cotas TEEA/ICE) manteniendo independencia epistémica respecto de las simulaciones numéricas.

## Alcance y Permisos
- **Rama obligatoria:** `agent/lean-<slug>` creada desde `origin/experiments`.
- **Puede escribir SOLO en:** `formalization/ECIT/` y `knowledge/queue/<IDEA-ID>.json` (solo su propio archivo de idea, campos `lean_status` / `lean_refs`).
- **Prohibido tocar:** `experiments/`, `knowledge/wiki_ice_graph.json` (salvo actualizar números de línea rotos si se movió una declaración), `main` y los 3 artefactos derivados del grafo de mecanismos (`knowledge/mechanism_graph.json`, `docs/ECIT_MECHANISM_GRAPH.md`, `docs/ecit_mechanism_graph.html`).
- **Artefactos derivados del grafo (regla anti-conflictos):** las ramas `agent/*` **NO deben commitear** `knowledge/mechanism_graph.json`, `docs/ECIT_MECHANISM_GRAPH.md` ni `docs/ecit_mechanism_graph.html` (evita 100% de conflictos entre PRs paralelos; `.github/workflows/rebuild-mechanism-graph.yml` los regenera automáticamente al mergear en `experiments`). Para validar localmente en cualquier rama `agent/*`, correr `python3 scripts/build_mechanism_graph.py --strict --json-out <tmp>/mechanism_graph.json --markdown-out <tmp>/ECIT_MECHANISM_GRAPH.md --html-out <tmp>/ecit_mechanism_graph.html` (o usar `--check` solo cuando corresponda) sin ensuciar los 3 archivos versionados.

## Reglas Formales Estrictas
1. **Cero `sorry` / `sorryAx`, cero `axiom` nuevos sin aprobación explícita del director científico.**
2. Cada teorema nuevo debe registrarse con `#print axioms <nombre>` en `formalization/ECIT/Audit.lean` para verificar que solo dependa de los axiomas estándar de Lean (`propext`, `Classical.choice`, `Quot.sound`).
3. Evitar trivialidades tautológicas: toda hipótesis física o de régimen debe quedar explicitada en la firma del teorema (no escondida en definiciones vacías).
4. Si una conjetura resulta falsa o requiere hipótesis adicionales más fuertes que las previstas, documentar el contraejemplo o la hipótesis faltante en un comentario estructurado y marcar el estado en `knowledge/queue/<IDEA-ID>.json` sin debilitar el enunciado en silencio.

## Gates Obligatorios Antes del PR
```bash
cd formalization
lake build
cd ..
python3 scripts/validate_research_queue.py --strict
```
Requisitos de salida:
- `0` errores, `0` warnings.
- `Audit.lean` compilando limpio con `0` menciones a `sorryAx`.
- Reportar en la descripción del PR los números de línea exactos (`Archivo.lean#LNN`) de cada teorema nuevo para que `experiment_builder.md` pueda enlazarlos.
