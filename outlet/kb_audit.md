# Auditoría Automática de la Base de Conocimiento ECIT (Wiki ICE)

**Estatus:** `PASS` · **Cadenas:** 6 · **Nodos:** 22 · **Primitivas Tier-0:** 7 · **Rango espacial:** 22.17 órdenes de magnitud (`1.0e-11 m` a `1.50e+11 m`)

## 1. Activación Condicional de Lentes ECIT

- **Lente FEC (Fuerza–Energía–Campo):** activo en **15/22** nodos (QNT-N1, QNT-N2, QNT-N3, AST-N0, AST-N3, HYD-N0, HYD-N1, HYD-N2, HYD-N5, FOR-N1, FOR-N4, BIO-N1, BIO-N2, DIC-N1, DIC-N2).
- **Lente Tiempo Relacional (τ, umbral stiffness ≥ 100.0):** activo en **8/22** nodos (QNT-N1, QNT-N3, AST-N2, HYD-N5, FOR-N0, FOR-N3, BIO-N2, DIC-N2).

## 2. Hubs Estructurales Detectados (Grado ≥ 2)

| Nodo Hub | Nombre | Grado entrante | Cadenas consumidoras externas |
| :--- | :--- | ---: | :--- |
| `HYD-N2` | Humedad de Suelo y Película Hídrica θ(t) | 4 | BIO, DIC, FOR |
| `HYD-N1` | Agua Líquida y Tensión Superficial γ(T) | 3 | BIO, FOR |
| `AST-N2` | Traslación Anual y Oblicuidad Axial (23.44°) | 2 | FOR, HYD |
| `BIO-N0` | Población Bacteriana y Autoinductor AHL | 2 | DIC |
| `FOR-N3` | Dosel Forestal Biestable F(t) (AAS) | 2 | HYD |

## 3. Cruces Inter-Cadena y Retroalimentaciones

- **Total de aristas inter-cadena:** 15 (incluyendo **3** retroalimentaciones explícitas).
  - `QNT-N3 --(prerequisite)--> HYD-N0`
  - `AST-N0 --(forcing)--> HYD-N1`
  - `AST-N3 --(forcing)--> HYD-N2`
  - `FOR-N3 --(feedback)--> HYD-N2`
  - `BIO-N2 --(feedback)--> HYD-N2`
  - `AST-N2 --(forcing)--> HYD-N5`
  - `FOR-N4 --(feedback)--> HYD-N5`
  - `HYD-N2 --(prerequisite)--> FOR-N0`
  - `AST-N1 --(forcing)--> FOR-N1`
  - `HYD-N1 --(prerequisite)--> FOR-N1`
  - `AST-N2 --(forcing)--> FOR-N3`
  - `HYD-N1 --(prerequisite)--> BIO-N0`
  - `HYD-N2 --(prerequisite)--> BIO-N1`
  - `BIO-N0 --(forcing)--> DIC-N0`
  - `HYD-N2 --(prerequisite)--> DIC-N1`

## 4. Integridad y Reglas de Poda

- **Errores detectados:** 0
- **Advertencias:** 0
