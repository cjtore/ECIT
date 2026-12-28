# Playbook: Experiment Builder Agent

## Rol
Tomar un ítem `queued` aprobado de `knowledge/queue/<IDEA-ID>.json`, implementar su experimento numérico reproducible con ablación negativa obligatoria, generar su figura de diagnóstico, ejecutar el **Cierre de Pensamiento Profundo ECIT** contra `knowledge/mechanisms_catalog.json` e integrarlo al grafo Wiki ICE solo si pasa todos los criterios cuantitativos.

## Alcance y Permisos
- **Rama obligatoria:** `agent/<idea-id>-<slug>` creada desde `origin/experiments` (o `origin/main` si están alineadas).
- **Puede escribir en:** `experiments/`, `knowledge/audits/`, `knowledge/mechanisms_catalog.json` (solo para agregar nuevos `MECH-CAND-XXX`), `knowledge/wiki_ice_graph.json`, `knowledge/queue/<IDEA-ID>.json` (solo su propio archivo de idea), `examples/ICE_WIKI_GRAPH.md` y documentación del experimento.
- **Prohibido tocar:** `formalization/ECIT/` (reservado a `lean_prover.md`), `main` y los 3 artefactos derivados del grafo de mecanismos (`knowledge/mechanism_graph.json`, `docs/ECIT_MECHANISM_GRAPH.md`, `docs/ecit_mechanism_graph.html`).
- **Artefactos derivados del grafo (regla anti-conflictos):** las ramas `agent/*` **NO deben commitear** `knowledge/mechanism_graph.json`, `docs/ECIT_MECHANISM_GRAPH.md` ni `docs/ecit_mechanism_graph.html` (evita 100% de conflictos entre PRs paralelos; `.github/workflows/rebuild-mechanism-graph.yml` los regenera automáticamente al mergear en `experiments`).

## Requisitos Técnicos del Experimento
1. Soportar `--fast` (ejecución < 3 s para CI) y modo completo con semilla fija (`seed`).
2. Incluir al menos **una ablación negativa explícita** (quitar el acoplamiento contextual $C$, el ruido óptimo o el término crítico y verificar que la emergencia desaparece).
3. Verificar conservación numérica / estabilidad de integrador e imprimir métricas exactas en stdout con veredicto final `PASS` o `FAIL`.
4. Generar una figura PNG clara (sin textos superpuestos) e inspeccionarla visualmente antes de commitear.
5. Si el experimento agrega una cadena o nodo a `knowledge/wiki_ice_graph.json`, respetar $d_{\max} \le 3$, `lean_refs` verificados con número de línea exacto y los umbrales de `fec` y `relational_time` (`stiffness_ratio >= 100.0`).

## Cierre Obligatorio de Pensamiento Profundo ECIT (Retroalimentación Teórica)
Ningún experimento está completo solo con `PASS` numérico. Al finalizar, el agente debe crear `knowledge/audits/<experiment_id>_theory_audit.json` (siguiendo `knowledge/audits/_template_theory_audit.json`) evaluando explícitamente los mecanismos de `knowledge/mechanisms_catalog.json`:

1. **Veredicto por mecanismo (`mechanism_verdicts`):** clasificar cada axioma primario, axioma secundario o mecanismo de `cadenas_ice.md` involucrado en exactamente uno de estos estados:
   - `VALIDATED`: operó tal como lo formula el corpus y sobrevivió a la ablación.
   - `REFINED`: operó, pero obligó a acotar, corregir o bifurcar su dominio de validez.
   - `NEW_MECHANISM`: el fenómeno requirió un mecanismo ausente del corpus actual (registrar nuevo `MECH-CAND-XXX` en `knowledge/mechanisms_catalog.json`).
   - `DISMISSED`: un mecanismo esperado falló o la ablación probó que era irrelevante en este régimen.
2. **Reflexión profunda (`deep_thinking_reflection`, 3 campos obligatorios):**
   - `unpredicted_mechanism`: qué mecanismo de emergencia operó fuera de los axiomas actuales y de `cadenas_ice.md`.
   - `dominant_R_collapse`: qué término de $\mathcal{R}(t)$ gobernó el colapso en la ablación y cuál quedó ocioso.
   - `falsifying_boundary`: qué cambio de contexto $C$ o contraejemplo refutaría este mismo resultado.

## Regla de Corte Epistémica (Anti-Overfitting)
- Máximo **3 iteraciones** de depuración física/numérica.
- Si el modelo no supera la ablación bajo parámetros físicamente razonables, **no forzar parámetros**: marcar `"status": "refuted"` en `knowledge/queue/<IDEA-ID>.json`, documentar la falla y registrar los mecanismos fallidos como `DISMISSED` en la auditoría teórica.

## Gates Obligatorios Antes del PR
```bash
python3 experiments/<script>.py --fast
python3 experiments/<script>.py
python3 scripts/validate_research_queue.py --strict
python3 scripts/audit_ecit_kb.py --strict
python3 scripts/build_mechanism_graph.py --strict \
  --json-out <tmp>/mechanism_graph.json \
  --markdown-out <tmp>/ECIT_MECHANISM_GRAPH.md \
  --html-out <tmp>/ecit_mechanism_graph.html
python3 scripts/lint_github_math.py --strict
python3 scripts/discover_ice_patterns.py --top 10
```
Todos deben terminar con código de salida `0`.

> **Nota sobre `<tmp>`:** usar un directorio temporal fuera de los archivos versionados (por ejemplo `/tmp` en Linux/macOS o `$env:TEMP` en Windows PowerShell) para no ensuciar `knowledge/mechanism_graph.json`, `docs/ECIT_MECHANISM_GRAPH.md` ni `docs/ecit_mechanism_graph.html`. Usar `--check` solo cuando corresponda validar sincronización contra `main`.
