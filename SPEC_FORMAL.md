# SPEC_FORMAL — Especificación Formal y Auditoría Inicial de ECIT

**Rama de trabajo:** `v3-lean-formalization`  
**Fuente auditada:** `paper/English/main.tex` (1544 líneas, feb 2025) y `theory/ECIT_Theory____Fuerza_Energia_Campo.pdf` (jul 2025)  
**Objetivo:** Depurar inconsistencias del manuscrito y separar definiciones construibles, axiomas, teoremas verificables en Lean 4 (`Mathlib`) e hipótesis físicas abiertas.

## 1. Auditoría inicial del repositorio y de `main.tex`

### Hallazgos resueltos en esta rama
- Se eliminaron las copias duplicadas en la raíz (`main.tex` y `ECIT_First_paper_English_V2.pdf`); la copia canónica en inglés queda en `paper/English/`.
- Se eliminó el archivo vacío `paper/English/.env`.

### Pendientes detectados en el contenido
1. **Sección duplicada en `paper/English/main.tex`:** `\section{The ICE Triad: Conceptual and Mathematical Foundations}` aparece dos veces en el manuscrito (la segunda con `\label{sec:triada_ICE}`). Conviene fusionarlas en una única sección coherente.
2. **Brecha con `README.md`:** el `README.md` declara validación en 12 sistemas complejos, pero `main.tex` contiene subsecciones cualitativas de aplicaciones y los apéndices A1–A3 sin listado numerado ni código de verificación.
3. **Notación sin tipado explícito para Lean 4:** símbolos como $h_{\text{ECIT}}$, $t_{\text{ECIT}}$, $\lambda$, $\kappa$, el producto $\circledast$ en $[\hat{I}_\alpha, \hat{C}_\beta]_{\circledast}$, el producto tensorial infinito $\bigotimes_{n=0}^\infty \tau_n$ y los dominios exactos de $\mathcal{G}$, $\Omega_C$ y $\mathcal{M}(t)$ requieren especificación de tipos y espacios antes de formalizarse.
4. **Rama obsoleta:** `cjtore-patch-1` solo añade `paper/English/.env` y está 7 commits detrás de `main`; puede eliminarse una vez confirmada esta limpieza.

## 2. Clasificación formal del núcleo ECIT

| Elemento | Origen | Categoría | Estado para Lean 4 |
| :--- | :--- | :--- | :--- |
| Tríada ICE $(I, C, E)$ y operadores $\Psi, \Phi$ | `main.tex` (Sec. 2 / Sec. 4) | **Definición** | Listo para Capa 1 (`ECIT/Triad.lean`) |
| Recursión $\text{ICE}(n) \to \text{ICE}(n+1)$ | `main.tex` (Sec. 2 / Sec. 8) | **Definición** | Listo para Capa 1 (`ECIT/Triad.lean`) |
| Tiempo propio relacional $\tau(t) = \int_0^t \frac{dt'}{\sqrt{1+\|\nabla_I E(t')\|^2}}$ | `main.tex` (Sec. 9) | **Definición** | Listo para Capa 2 (`ECIT/RelationalTime.lean`) |
| Funcional de persistencia $R(t)$ y puntos críticos $PC(I)$ | `main.tex` (Sec. 3, 5, 7) | **Definición** | Requiere fijar espacio normado ($\mathbb{R}^n$) |
| Contexto mínimo $C_{\min}(E)$ | `main.tex` (Sec. 5) | **Definición / Teorema** | Requiere hipótesis de finitud o compacidad |
| Fuerza $F = -\nabla_x \mathcal{R}$ y energía $E_\tau = -\mathcal{R}(\tau)$ | `Fuerza_Energia_Campo.pdf` | **Definición variacional** | Listo para Capa 3 (`ECIT/Models.lean`) |
| Meta-Axioma MRU y Axiomas 1–8 (ASMB, ASR, RQA, AUH, APC, AAS, ETA, AIC) | `main.tex` (Sec. 6) | **Axiomas candidatos** | No postular en bloque; validar con modelo |
| Gravedad $G_{\mu\nu}^{\text{(ECIT)}}$, Maxwell desde $\delta\mathcal{R}/\delta\phi_i=0$, mediación $[\Psi,\phi_i]_\odot$ | `main.tex` / `Fuerza_Energia_Campo.pdf` | **Conjetura física** | Fuera del alcance inicial en Lean 4 |
| Cuantización dimensional ($h_{\text{ECIT}}, t_{\text{ECIT}}$) y jerarquía $\bigotimes_{n=0}^\infty \tau_n$ | `main.tex` (Sec. 5, 9) | **Conjetura / Notación abierta** | Requiere definición operacional previa |

## 3. Primeros teoremas objetivo en Lean 4 (`Mathlib`)

1. **T1 — Monotonicidad e invertibilidad de $\tau(t)$:** si $t \mapsto \|\nabla_I E(t)\|$ es continua en $[0, T]$, entonces $\tau(t)$ es estrictamente creciente y continua.
2. **T2 — Cota de dilatación relacional:** para todo $t > 0$, se cumple $0 < \tau(t) \le t$, con igualdad $\tau(t) = t$ si y solo si $\|\nabla_I E(t')\| = 0$ en $[0, t]$.
3. **T3 — Estabilidad de invariancias (Axioma 1):** el núcleo $\mathfrak{H} = \ker(\varphi_C)$ forma un subgrupo que preserva el contexto $C$.
4. **T4 — No conmutatividad operacional:** condiciones explícitas bajo las cuales $\Psi(C_i, C_j) \neq \Psi(C_j, C_i)$.
5. **T5 — Existencia de contexto mínimo $C_{\min}(E)$:** garantizada cuando el conjunto de contextos admisibles es finito o compacto y no vacío.
6. **T6 — Consistencia del núcleo mínimo:** construcción de al menos un modelo concreto (discreto o sobre $\mathbb{R}^n$) que satisface la tríada ICE, $\mathcal{R}$ y $F = -\nabla_x \mathcal{R}$.

## 4. Criterio de calidad para la formalización

- Todo archivo en `formalization/` debe compilar con `lake build` sin `sorry`.
- Auditar cada teorema con `#print axioms` para asegurar que no se introduzcan axiomas ocultos ni contradicciones.
