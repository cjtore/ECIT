---
title: "Nota 01: Qué Prueba (y Qué No Prueba) Lean 4 en ECIT"
author: "César Jacinto Briatore"
date: "2026"
language: "es"
license: "CC BY 4.0"
---

# Nota 01: Qué Prueba (y Qué No Prueba) Lean 4 en ECIT

## Objeción esperable
> *"Formalizar una teoría física en un asistente de pruebas como Lean 4 puede dar la falsa impresión de que la naturaleza obedece los axiomas de la teoría."*

## Qué está demostrado en Lean 4
La verificación en Lean 4 (`T1–T39`, auditados en [`Audit.lean`](../../formalization/ECIT/Audit.lean#L19) sin `sorryAx` ni axiomas propios) certifica exclusivamente **consistencia deductiva y validez condicional**: dadas definiciones explícitas e hipótesis matemáticas $H$, las conclusiones $C$ se siguen sin brechas lógicas, errores algebraicos ni supuestos ocultos.

En particular, al formalizar axiomas del documento fundacional que contenían series infinitas sin hipótesis de convergencia, se optó por **truncamientos finitos explícitos** (`Finset.range`) en lugar de postular convergencia gratuita:

- **Causalidad Polivalente (APC, Axioma 5):** la expansión multipolar se formaliza sobre una suma finita de $N+1$ términos, probando el límite local clásico en [`apc_classical_local_limit`](../../formalization/ECIT/PrimaryAxioms.lean#L90) y la cota de flujo en [`apc_multipole_flux_bound`](../../formalization/ECIT/PrimaryAxioms.lean#L99).
- **Termodinámica Extendida (ETA, Axioma 7):** el balance entrópico se formaliza sobre $M$ parámetros de orden emergente en [`eta_classical_thermodynamic_limit`](../../formalization/ECIT/SecondaryAxioms.lean#L102), [`eta_pcp_order_creation_bound`](../../formalization/ECIT/SecondaryAxioms.lean#L111) y [`eta_relational_energy_identity`](../../formalization/ECIT/SecondaryAxioms.lean#L123).

## Qué está falsado o acotado
Lean 4 **no** demuestra que un sistema físico real satisfaga las hipótesis de ningún teorema de ECIT. Cuando un experimento numérico viola una hipótesis —como ocurrió con el PCP puntual en vidrio de espín (`exp07`) o con la razón de amplitud en turbulencia 2D (`exp06`)—, el repositorio registra la falsación y restringe formalmente el alcance de los teoremas mediante una capa nueva (Capa 11).

## Qué sigue abierto
El paso de sumas finitas ($N$ o $M$ modos) a límites asintóticos infinitos requiere normas específicas de decaimiento (por ejemplo, sumabilidad absoluta $`\sum |M_k| < \infty`$ o decaimiento espectral $`\sum |\theta_k d\Lambda_k| < \infty`$) que dependen del sistema físico concreto y deben justificarse dominio por dominio.
