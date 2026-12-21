---
title: "Especificación de Base de Conocimiento ECIT Automatizable (Esquema, Poda y Lentes FEC/τ)"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Especificación de Base de Conocimiento ECIT Automatizable

**Archivos del contrato:** [`knowledge/schema.json`](../knowledge/schema.json) · [`knowledge/primitives.json`](../knowledge/primitives.json) · [`knowledge/wiki_ice_graph.json`](../knowledge/wiki_ice_graph.json) · [`scripts/audit_ecit_kb.py`](../scripts/audit_ecit_kb.py)  
**Marco metodológico:** [`TEEA_LATENT_DISCOVERY_PROTOCOL.md`](TEEA_LATENT_DISCOVERY_PROTOCOL.md)

## 1. Objetivo

Establecer un contrato legible por máquina para expandir recursivamente los contextos habilitadores ($`C_{\min}`$) de fenómenos científicos de frontera **sin explosión exponencial**, **sin inflación retórica** y **sin auto-merge a `main`**.

## 2. Reglas de Poda de la Recursión (`pruning_policy`)

1. **Parada en Primitivas Consolidadas (`Estrato 0`):** Todo elemento básico de física o química de manual se registra una sola vez en `knowledge/primitives.json` con `stop_recursion: true` y su lista explícita de `frontier_break_conditions`. La expansión automática se detiene al tocar una primitiva salvo ruptura de régimen documentada.
2. **Promoción por Grado de Hub (`hub_promotion_min_in_degree = 2`):** Un nodo intermedio solo justifica un experimento Python dedicado (`expNN`) cuando abastece como $`C_{\min}`$ a al menos dos cadenas independientes o resuelve un cruce de frontera prioritario.
3. **Cota de Profundidad (`max_recursion_depth = 3`):** Todo barrido desatendido corta a profundidad 3 y encola hojas no resueltas en `research/ideas_queue.jsonl` (correlato operativo de `T29` `chain_length_bound`).
4. **Prohibición de Auto-Merge (`auto_merge_main = false`):** Un agente desatendido solo puede abrir borradores en `experiments` o reportes en `outlet/`; la promoción a `main` requiere CI verde + revisión humana.

## 3. Disparadores Cuantitativos para FEC y Tiempo Relacional ($\tau$)

El auditor `scripts/audit_ecit_kb.py --strict` verifica automáticamente que los lentes ECIT no se usen como adorno textual:

- **Lente FEC (Fuerza–Energía–Campo):** `lenses.fec.active = true` **exige** declarar el campo o paisaje de potencial concreto en `potential_or_field` (gradientes espaciales, potenciales de marea, campos quimiotácticos o acoplamiento sistema–baño).
- **Lente Tiempo Relacional ($\tau$):** `lenses.relational_time.active = true` **exige** `stiffness_ratio >= 100.0` (separación de al menos dos órdenes de magnitud entre escalas temporales acopladas, como latencia de esporas/semillas, efecto Zeno o incendios frente a crecimiento forestal). Si `stiffness_ratio >= 100.0`, el auditor exige activarlo; si es menor, exige mantenerlo desactivado.

## 4. Ejecución en Local y CI

```bash
python3 scripts/audit_ecit_kb.py --strict
```

El comando corre sin dependencias externas (solo biblioteca estándar de Python 3) y genera `outlet/kb_audit.json` y `outlet/kb_audit.md` con el ranking de hubs, inventario de cruces inter-cadena y verificación de integridad.
