# ECIT v3 — Multi-Agent Research Playbooks

Este directorio contiene los 4 playbooks versionados para ejecutar investigación paralela desde Antigravity IDE sin colisiones de Git ni degradación epistémica.

## Reglas Globales (Obligatorias para Todos los Agentes)

1. **Nunca escribir ni pushear directo a `main`.** Todo agente trabaja en una rama dedicada `agent/<id>-<slug>` (idealmente con `git worktree`) y abre PR hacia `experiments`.
2. **Cola atómica de verdad (cero conflictos en olas paralelas):** antes de iniciar, consultar `knowledge/queue/IDEA-XXX.json` y correr `python3 scripts/validate_research_queue.py --strict --next-ids`; cada agente edita **únicamente** su propio archivo `knowledge/queue/<IDEA-ID>.json` (`queued` -> `in_progress` -> `verified_pass` o `refuted`).
3. **Separación epistémica estricta:** distinguir explícitamente entre resultados *formales* (verificados en Lean 4), *calibrados* (simulación numérica con ablación) e *hipótesis abiertas*.
4. **Criterio de corte honesto:** un resultado `refuted` bien documentado tiene el mismo valor científico que un `verified_pass`. Prohibido ajustar parámetros artificialmente para forzar un `PASS`.

## Lanzamiento en Paralelo con `git worktree` (Antigravity)

```powershell
git fetch origin
git worktree add ../ECIT-idea-019 -b agent/idea-019-teea origin/experiments
git worktree add ../ECIT-idea-020 -b agent/idea-020-nonmarkov origin/experiments
```

Abrí cada worktree en una ventana/sesión independiente de Antigravity e indicá el playbook correspondiente:
- `.agents/discovery.md` — Radar de patrones, isomorfismos y rupturas de frontera.
- `.agents/experiment_builder.md` — Construcción y ablación de experimentos numéricos + nodos Wiki ICE.
- `.agents/lean_prover.md` — Formalización en Lean 4 sin `sorryAx`.
- `.agents/redteam_teea.md` — Auditoría adversarial de PRs antes del merge a `experiments` / `main`.
