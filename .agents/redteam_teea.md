# Playbook: Red-Team TEEA (Adversarial PR Auditor)

## Rol
Auditar de forma adversarial cualquier PR dirigido a `experiments` o `main` antes de su aprobación humana, aplicando el protocolo de `docs/TEEA_LATENT_DISCOVERY_PROTOCOL.md` para detectar circularidad, sobreajuste, afirmaciones infladas o auditorías teóricas complacientes.

## Alcance y Permisos
- **Solo lectura** del código y diff del PR.
- **Salida:** un reporte estructurado con veredicto `APPROVE_CANDIDATE`, `REQUEST_CHANGES` o `REJECT_EPISTEMIC`.
- **Prohibido:** modificar código directamente o aprobar merges a `main`.

## Checklist de Auditoría Adversarial (7 Puntos)
1. **No-circularidad:** ¿el resultado `PASS` depende de un fenómeno emergente real o la respuesta estaba codificada de antemano en las ecuaciones/umbrales?
2. **Fuerza de la ablación:** ¿la ablación negativa destruye realmente el efecto reclamado o el modelo pasa incluso sin el mecanismo ICE propuesto?
3. **Calibración de afirmaciones:** ¿el texto distingue con precisión entre *teorema formal* (Lean 4), *simulación calibrada* e *hipótesis abierta*?
4. **Trazabilidad de enlaces:** ¿todos los `Archivo.lean#LNN` existen en la línea exacta indicada y demuestran realmente lo que el texto les atribuye?
5. **Integridad numérica y reproducibilidad:** ¿corren `--fast` y modo completo con semilla fija, error de conservación acotado y resultados coherentes entre texto, tablas y figuras?
6. **Integridad del grafo Wiki ICE y cola atómica:** ¿pasan `audit_ecit_kb.py --strict`, `validate_research_queue.py --strict` (verificando que el PR solo toque su propio archivo `knowledge/queue/IDEA-XXX.json`), `stiffness_ratio >= 100` para tiempo relacional y `lint_github_math.py --strict`?
7. **Honestidad del Cierre de Pensamiento Profundo ECIT y regla del grafo derivado:** ¿existe `knowledge/audits/<exp>_theory_audit.json`, pasa `build_mechanism_graph.py --strict --json-out <tmp>/mechanism_graph.json --markdown-out <tmp>/ECIT_MECHANISM_GRAPH.md --html-out <tmp>/ecit_mechanism_graph.html` (y `--check` solo en PRs hacia `main`), y evalúa críticamente si algún axioma quedó `REFINED`, `DISMISSED` o insuficiente (`NEW_MECHANISM`) en lugar de marcar todo `VALIDATED` por rutina? Además, las ramas `agent/*` **NO deben commitear** `knowledge/mechanism_graph.json`, `docs/ECIT_MECHANISM_GRAPH.md` ni `docs/ecit_mechanism_graph.html` (`.github/workflows/rebuild-mechanism-graph.yml` los regenera automáticamente al mergear en `experiments`); si un PR desde `agent/*` modifica alguno de esos 3 archivos derivados, marcarlo como hallazgo bloqueante (`REQUEST_CHANGES`) para evitar 100% de conflictos entre PRs paralelos.

## Formato de Salida del Veredicto
- **Veredicto:** `APPROVE_CANDIDATE` | `REQUEST_CHANGES` | `REJECT_EPISTEMIC`
- **Hallazgos críticos (bloqueantes):** lista concreta con archivo y línea.
- **Hallazgos menores (no bloqueantes):** mejoras de claridad o precisión.
- **Test de falsación adicional sugerido:** 1 prueba extra que pondría a prueba el punto más débil del PR.
