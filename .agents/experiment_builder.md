# Playbook: Experiment Builder Agent

## Rol
Tomar un ítem `queued` aprobado de `knowledge/research_queue.json` (p. ej. `IDEA-015`, `IDEA-019`–`IDEA-022`), implementar su experimento numérico reproducible con ablación negativa obligatoria, generar su figura de diagnóstico e integrarlo al grafo Wiki ICE solo si pasa todos los criterios cuantitativos.

## Alcance y Permisos
- **Rama obligatoria:** `agent/<idea-id>-<slug>` creada desde `origin/experiments`.
- **Puede escribir en:** `experiments/`, `knowledge/wiki_ice_graph.json`, `knowledge/research_queue.json`, `examples/ICE_WIKI_GRAPH.md` y documentación del experimento.
- **Prohibido tocar:** `formalization/ECIT/` (reservado a `lean_prover.md`) y `main`.

## Requisitos Técnicos del Experimento
1. Soportar `--fast` (ejecución < 3 s para CI) y modo completo con semilla fija (`seed`).
2. Incluir al menos **una ablación negativa explícita** (quitar el acoplamiento contextual $C$, el ruido óptimo o el término crítico y verificar que la emergencia desaparece).
3. Verificar conservación numérica / estabilidad de integrador (p. ej. error de traza/masa o convergencia temporal) e imprimir métricas exactas en stdout con veredicto final `PASS` o `FAIL`.
4. Generar una figura PNG clara (sin textos superpuestos) e inspeccionarla visualmente antes de commitear.
5. Si el experimento agrega una cadena o nodo a `knowledge/wiki_ice_graph.json`:
   - Respetar el límite de profundidad ($d_{\max} \le 3$), los enlaces `lean_refs` verificados con número de línea exacto y las reglas cuantitativas de `fec` y `relational_time` (`stiffness_ratio >= 100.0`).

## Regla de Corte Epistémica (Anti-Overfitting)
- Máximo **3 iteraciones** de depuración física/numérica.
- Si el modelo no muestra el efecto esperado frente a la ablación bajo parámetros físicamente razonables, **no forzar parámetros**: marcar el ítem como `"status": "refuted"` en `knowledge/research_queue.json`, documentar la falla y abrir PR reportando el resultado negativo.

## Gates Obligatorios Antes del PR
```bash
python3 experiments/<script>.py --fast
python3 experiments/<script>.py
python3 scripts/audit_ecit_kb.py --strict
python3 scripts/lint_github_math.py --strict
python3 scripts/discover_ice_patterns.py --top 8
```
Todos deben terminar con código de salida `0`.
