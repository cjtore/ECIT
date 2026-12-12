# Formalización de ECIT en Lean 4

Proyecto inicial de verificación formal para la rama `v3-lean-formalization`, alineado con `SPEC_FORMAL.md`.

## Estructura

- `ECIT/Triad.lean` — **Capa 1:** estructura `ICESystem`, transición recursiva `ICE(n) -> ICE(n+1)`, punto fijo, Teorema T3 (Axioma 1 ASMB), Teorema T4 (no conmutatividad operacional) y Teorema T5 (existencia de contexto mínimo).
- `ECIT/RelationalTime.lean` — **Capa 2:** tiempo propio relacional `τ(t)`, Teorema T1 (monotonicidad estricta), Teorema T2 (cota de dilatación `0 ≤ τ(t) ≤ t`) y límite clásico.
- `ECIT/Models.lean` — **Capa 3:** Teorema T6 (modelo cuadrático consistente sobre `ℝ` que satisface `F = -∂R/∂x`, equilibrio y máximo de energía relacional `E_τ = -R`).

## Cómo compilar en tu máquina

Requiere [elan](https://github.com/leanprover/elan) (gestor de toolchains de Lean 4):

```bash
cd formalization
lake exe cache get
lake build
```

Para auditar que no haya axiomas ocultos ni `sorry`, podés abrir cualquier archivo en VS Code con la extensión `lean4` y añadir al final `#print axioms ECIT.relationalTime_bounds` o `#print axioms ECIT.force_eq_neg_deriv_R`.
