# Reporte Científico Desatendido — Batería Intensiva ECIT v3 (`ANTIGRAVITY_REPORT_01`)

- **Rama:** `exp/antigravity-sweep-01` (derivada de `origin/main`)
- **Agente:** `antigravity`
- **Fecha (UTC):** `2026-12-17T04:05:00Z`
- **Hardware:** Intel Core i7-1165G7 @ 2.80 GHz (4 núcleos / 8 hilos, 31.7 GB RAM, CPU sin GPU dedicada)
- **Entorno:** Windows, Python `3.13.15`, NumPy, SciPy, Matplotlib, Pytest (`6/6` tests existentes en verde)
- **Protocolo anti-sesgo:** Todos los umbrales de `PASS` vs. `FALSIFIED` se fijaron e imprimieron antes de correr los barridos. **Ningún umbral, semilla ni hiperparámetro fue modificado a posteriori** para convertir un `FALSIFIED` en `PASS`.

---

## 1. Resumen Ejecutivo del Lote (`exp05`–`exp09`)

Tras agregar `exp05`–`exp08` sobre la base `exp01`–`exp04`, el agregador (`outlet/physics_batch/SUMMARY.md`) registra **`PASS=6`, `FALSIFIED=2`, `ERROR=0`** (`overall_status = FALSIFIED_DETECTED`).

| Exp | Script | Mecanismo ECIT | Estado | Tiempo (full) | Tiempo (`--fast`) | Resultado Principal |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| **Exp 05** | `exp05_ising_fss.py` | PCP + $d\tau/dT$ + Fisher $g_{ab}$ | **`PASS`** | 115.08 s | 5.81 s | $L \in \{32,64,128\}$ (5 semillas): $\hat{T}_c(\text{PCP}, L=128) = 2.2712 \pm 0.0053$ (err `0.0020` vs. Onsager `2.2692`); $\min(d\tau/dT): 0.292 \to 0.145$. |
| **Exp 06** | `exp06_ns2d_pseudospectral.py` | $d\tau/dt$ (T23) + $\Phi_k$ espectral | **`FALSIFIED`** | 8.41 s | 1.92 s | T23 exacto ($\rho_s = -1.0000$ en 3/3 $\nu$) y coherencia de fase $C_{\text{low}} \gg C_{\text{high}}$ (+0.20), pero en $\nu=10^{-4}$ la cascada directa de enstrofía eleva $Z_{\text{high}}(t)/Z_{\text{high}}(0) = 1.1095 > Z_{\text{low,ret}} = 0.570$. |
| **Exp 07** | `exp07_spin_glass_adversarial.py` | PCP puntual + $\Phi(q_{EA})$ | **`FALSIFIED`** | 2.07 s | 1.36 s | Ruptura esperada de PCP puntual en vidrio EA 2D ($\pm J$): `35.4%` de pasos con $\Delta \mathcal{R}_{\text{micro}} > 0$ (umbral $\le 5\%$). Proyección $\Phi(q_{EA})$ de trayectoria única **no** rescata monotonicidad estricta (`37.5%`). |
| **Exp 08** | `exp08_percolation_3d_ice.py` | $\Omega(p)$ (T31a) + ICE 3D (T29–T30) | **`PASS`** | 0.98 s | 0.74 s | Percolación 3D ($L=32$, $p_c = 0.3116$): $\Omega$ salta `+0.854`, pico $d\Omega/dp$ en $\hat{p} = 0.340$ (err `0.0284`); subsunción ICE $2\times 2\times 2$ verificada en $k=2,3,4$ (`gap ≥ 0.892`, $\Omega^{(k)}_{\text{sup}} = 1.000$). |
| **Exp 09** | `teea_prototype` / `holographic_ood` | TEEA + OOD (`IDEA-001`, `003`, `006`) | **`OMITTED`** | — | — | Sin API keys en el entorno; Ollama local (`gemma4:12b`, `qwen3.8:27b`) en CPU tarda `21.77 s` por 5 tokens (con tokens de razonamiento vacíos), inviable para corrida completa desatendida. |

---

## 2. Análisis Detallado por Experimento

### Exp 05 — `exp05_ising_fss.py` (Ising 2D Finite-Size Scaling) — **`PASS`**
- **Método:** Dinámica exacta de clústeres **Swendsen–Wang** (`scipy.sparse.csgraph.connected_components`) eliminando el *critical slowing down* ($z \approx 0.25$) + 1 barrido Metropolis checkerboard sobre copia para medir la retención contextual `pc_overlap` sin sesgo dinámico. 5 semillas independientes por tamaño $L \in \{32, 64, 128\}$, grilla densa de 25 temperaturas en $[2.05, 2.60]$.
- **Resultados cuantitativos ($T_c^{\text{Onsager}} = 2.2691853$, $\nu = 1$):**

| $L$ | $\hat{T}_c(\text{PCP})$ | $\sigma_{\text{seed}}(\text{PCP})$ | $\hat{T}_c(\text{Fisher})$ | $\hat{T}_c(\chi)$ | $|\Delta T_c(\text{PCP})|$ | $|\Delta T_c(\chi)|$ | $\min(d\tau/dT)$ |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 32 | `2.27242` | `0.03300` | `2.36493` | `2.32527` | `0.00324` | `0.05608` | `0.29162` |
| 64 | `2.28427` | `0.01549` | `2.31070` | `2.30174` | `0.01509` | `0.03255` | `0.24642` |
| 128 | `2.27123` | `0.00534` | `2.28807` | `2.28522` | `0.00204` | `0.01603` | `0.14521` |

- **Ajustes de ley de potencias $|\hat{T}_c(L) - T_c| \propto L^{-1/\nu}$:**
  - Susceptibilidad $\chi$: $\hat{\nu}_\chi = 1.1072$ ($R^2 = 0.9943$, excelente acuerdo con $\nu = 1$).
  - Métrica Fisher $\sqrt{\det g_{ab}}$: $\hat{\nu}_{\text{Fisher}} = 0.8540$ ($R^2 = 0.9997$, consistente con $\nu = 1$).
  - PCP: $\hat{\nu}_{\text{PCP}} = 3.0223$ ($R^2 = 0.0480$) — **observación honesta:** el ajuste log-log de PCP es ruidoso porque ya en $L=32$ el desplazamiento medio de PCP (`+0.0032`) es menor que su dispersión entre semillas (`0.0330`), evidenciando que $\hat{T}_c(\text{PCP})$ tiene un sesgo de tamaño finito mucho más pequeño que $\chi$, pero mayor varianza por derivación numérica `np.gradient`. La desviación estándar entre semillas cae limpiamente ($0.0330 \to 0.0155 \to 0.0053$).
- **Figura:** `outlet/physics_batch/figures/exp05_ising_fss.png`

---

### Exp 06 — `exp06_ns2d_pseudospectral.py` (Navier–Stokes 2D Seudoespectral) — **`FALSIFIED`** *(Hallazgo Científico #1)*
- **Método:** Solver seudoespectral FFT 2D vorticidad–función de corriente en $[0, 2\pi)^2$, malla $N=128$, *dealiasing* 2/3 de Orszag, RK4 ($\Delta t = 0.005$, 600 pasos, $t_{\text{end}} = 3.0$), viscosidades $\nu \in \{10^{-3}, 5\cdot 10^{-4}, 10^{-4}\}$, corte espectral $\Phi_k$ en $k_c = 8$. Balance de enstrofía $-dZ/dt = 2\nu P(t)$ verificado con error relativo $\le 2.1\times 10^{-4}$.
- **Resultados cuantitativos:**

| $\nu$ | $\rho_s(d\tau/dt, 2\nu P)$ | $\min(d\tau/dt)$ | $\bar{C}_{\text{low}}$ ($\Phi_k$) | $\bar{C}_{\text{high}}$ | $t_{1/2}^{\text{low}}$ vs. $t_{1/2}^{\text{high}}$ | $Z_{\text{low,ret}}$ | $Z_{\text{high,ret}}$ |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `1e-3` | **`-0.99997`** | `0.96374` | `0.2951` | `0.0959` | `0.700` vs. `0.175` | `0.4902` | `0.3005` |
| `5e-4` | **`-1.00000`** | `0.98233` | `0.2931` | `0.0936` | `0.700` vs. `0.175` | `0.5309` | `0.4931` |
| `1e-4` | **`-0.99997`** | `0.99630` | `0.2922` | `0.0893` | `0.675` vs. `0.175` | `0.5700` | **`1.1095`** |

- **Diagnóstico de la falsación:**
  1. **T23 confirmado con precisión de máquina:** la tasa de tiempo relacional $d\tau/dt$ derivada numéricamente de $Z(t)/Z(0)$ escala con correlación de Spearman $\rho_s = -1.0000$ frente a la disipación viscosa $2\nu P(t)$ en las 3 viscosidades.
  2. **Coherencia de fase de $\Phi_k$ confirmada:** los modos gruesos ($|k| \le 8$) mantienen una vida media de autocorrelación $4\times$ mayor que los modos finos ($t_{1/2}^{\text{low}} \approx 0.70$ vs. $t_{1/2}^{\text{high}} = 0.175$, brecha $\bar{C}_{\text{low}} - \bar{C}_{\text{high}} \approx +0.20$).
  3. **Por qué dio `FALSIFIED`:** El criterio pre-registrado exigía conjuntamente $Z_{\text{low}}(t_{\text{end}})/Z_{\text{low}}(0) > Z_{\text{high}}(t_{\text{end}})/Z_{\text{high}}(0)$ en todas las viscosidades. A baja viscosidad ($\nu = 10^{-4}$, alto Reynolds), la **cascada directa de enstrofía de Kraichnan–Batchelor** bombea enstrofía desde escalas intermedias hacia modos altos más rápido de lo que la viscosidad la disipa ($Z_{\text{high,ret}} = 1.1095 > 1$), aun cuando las fases de esos modos altos ya se decorrelacionaron completamente ($\bar{C}_{\text{high}} = 0.089$).
  4. **Implicación teórica:** En turbulencia 2D a alto Reynolds, la *persistencia macroscópica* bajo $\Phi_k$ corresponde a **coherencia de fase/estructura** ($C_{\text{low}}(t)$), no a la razón de amplitud de enstrofía $Z_{\text{band}}(t)/Z_{\text{band}}(0)$ (que es contaminada por flujo no-local de cascada directa). Registrado como `IDEA-010`.
- **Figura:** `outlet/physics_batch/figures/exp06_ns2d_pseudospectral.png`

---

### Exp 07 — `exp07_spin_glass_adversarial.py` (Vidrio de Espín 2D Edwards–Anderson) — **`FALSIFIED`** *(Hallazgo Científico #2)*
- **Método:** Red cuadrada 2D con acoplamientos frustrados aleatorios $J_{ij} \in \{-1, +1\}$ ($L \in \{32, 48\}$, `quench` a $T=0.60$ y `anneal` $2.40 \to 0.60$, 700 barridos MC, ventana $W=24$ para $q_{EA}(t)$ y detección de escapes de valles filtrando espines *rattlers* de campo $h_i=0$), más control ferromagnético ($J_{ij}=+1$, $L=48$).
- **Resultados cuantitativos:**

| Corrida | $e_{\text{final}}$ | Violaciones $\Delta\mathcal{R}_{\text{micro}} > 0$ | $q_{EA,\text{final}}$ | Violaciones $\Delta\mathcal{R}_\Phi(q_{EA}) > 0$ | Escapes de valle ($N$, mediana / máx barridos) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `ea_L32_quench` | `-1.3809` | **`29.19%`** | `0.8426` | **`41.07%`** | `18` (med `32.0`, máx `74`) |
| `ea_L32_anneal` | `-1.3945` | **`36.30%`** | `0.8423` | **`30.36%`** | `11` (med `26.0`, máx `82`) |
| `ea_L48_quench` | `-1.3663` | **`34.52%`** | `0.8118` | **`48.21%`** | `18` (med `31.5`, máx `70`) |
| `ea_L48_anneal` | `-1.3585` | **`41.48%`** | `0.8049` | **`30.36%`** | `13` (med `23.0`, máx `77`) |
| `ferro_control` ($L=48$) | `-1.9045` | `17.04%` | `0.9300` | `48.21%` | `4` (med `151.0`, máx `248`) |

- **Diagnóstico de la falsación:**
  1. **Ruptura cuantitativa del PCP puntual:** En todos los protocolos frustrados, entre `29.2%` y `41.5%` (media `35.4%`) de los pasos violan $\Delta\mathcal{R}_{\text{micro}} \le 0$ debido a activación térmica sobre barreras metaestables, con tiempos de permanencia de cola ancha (`max/median` hasta `3.35×`).
  2. **¿Rescata $\Phi(q_{EA})$ la monotonicidad?** **NO** a nivel de trayectoria individual: una vez que la trayectoria alcanza la meseta vidriosa ($q_{EA} \approx 0.81\text{--}0.84$), las fluctuaciones térmicas dentro del valle hacen que $\mathcal{R}_\Phi(t) = 1 - q_{EA}(t)$ oscile en ambos sentidos (`30.4%–48.2%` de pasos con $\Delta\mathcal{R}_\Phi > 0$, promedio `37.5%`). Incluso en el control ferromagnético a $T=0.60$, una sola trayectoria tiene `17.0%` de fluctuaciones térmicas ascendentes.
  3. **Implicación teórica:** El PCP determinista puntual ($d\mathcal{R}/dt = -(\mathcal{R}')^2 \le 0$, T12–T13) **no** se sostiene sobre trayectorias estocásticas individuales a $T > 0$ ni en paisajes frustrados; su dominio formal correcto es el nivel de **ensamble / energía libre / divergencia KL** (teorema H de Fokker–Planck: $\frac{d}{dt} D_{\text{KL}}(p_t \| p_{\text{eq}}) \le 0$). Registrado como `IDEA-009`.
- **Figura:** `outlet/physics_batch/figures/exp07_spin_glass_adversarial.png`

---

### Exp 08 — `exp08_percolation_3d_ice.py` (Percolación 3D y Cadenas ICE) — **`PASS`**
- **Método:** Percolación de sitios en red cúbica 3D ($L=32$, conectividad 6-vecinos en C vía `scipy.ndimage.label`, 24 repeticiones por $p$, 13 puntos en $[0.15, 0.65]$) + cadenas ICE de longitud $k \in \{2, 3, 4\}$ ($32 \to 8 \to 4 \to 2$) mediante coarse-graining por bloques $2\times 2\times 2$ (regla de pilares de Reynolds–Stanley–Klein).
- **Resultados cuantitativos:**
  - Emergencia $E(p)$: `0.000` en $p=0.20$ $\to$ `0.375` en $p=0.312$ $\to$ `0.625` en $p=0.325$ $\to$ `1.000` en $p=0.45$.
  - Parámetro de orden $\Omega(p) \in [0, 1]$ (T31a): salta `+0.8539` (`0.1430` $\to$ `0.9969`) con pico de $d\Omega/dp$ en $\hat{p} = 0.340$ (error `0.0284` respecto a $p_c^{\text{3D}} = 0.311608$).
  - Subsunción ICE (T29–T30, cota estructural $N_{\max} = \log_8(32^3) = 5.0$):
    - `k=2` ($L_c=8$, compresión $64\times$): $p_{\text{sub}} = 0.0311$, $p_{\text{sup}} = 0.9236$ (gap `0.8925`), $\Omega_{\text{sup}} = 1.0000$.
    - `k=3` ($L_c=4$, compresión $512\times$): $p_{\text{sub}} = 0.0033$, $p_{\text{sup}} = 0.9987$ (gap `0.9954`), $\Omega_{\text{sup}} = 1.0000$.
    - `k=4` ($L_c=2$, compresión $4096\times$): $p_{\text{sub}} = 0.0000$, $p_{\text{sup}} = 1.0000$ (gap `1.0000`), $\Omega_{\text{sup}} = 1.0000$.
- **Figura:** `outlet/physics_batch/figures/exp08_percolation_3d_ice.png`

---

### Exp 09 (Opcional: TEEA / Holographic OOD con `log1p`) — **`OMITTED` (sin `ERROR`)**
- Se verificaron variables de entorno (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `DEEPSEEK_API_KEY`, `OPENROUTER_API_KEY`): ninguna configurada.
- Se verificó Ollama local: instalados `gemma4:12b` (8 GB) y `qwen3.8:27b` (17 GB), pero en este host CPU-only (i7-1165G7), un ping mínimo de `num_predict=5` a `gemma4:12b` tardó `21.77 s` (consumidos en tokens internos de razonamiento). Correr 30 casos OOD × 6 prompts + TruthfulQA/HaluEval excedería múltiples horas.
- Siguiendo las reglas de la misión, se omite limpiamente sin marcar `ERROR`. Comando listo para host con GPU o API:
  ```bash
  python3 experiments/holographic_ood/run_holographic_ood.py --backend ollama --model <modelo_rapido> --resume
  python3 experiments/teea_prototype/run_real_benchmark.py --backend ollama --model <modelo_rapido> --datasets truthfulqa,underdetermined --limit 160 --resume
  ```

---

## 3. Propuestas Teóricas y de Formalización Lean 4 (T32+, sin tocar el núcleo formal)

En cumplimiento de la regla de intangibilidad de `formalization/ECIT/*.lean` y `theory/**`, las dos falsaciones obtenidas se registran como propuestas formales nuevas en `research/ideas_queue.jsonl`:

1. **`IDEA-009` / Propuesta `T32` (derivada de Exp 07 — Vidrio EA 2D):** *Reformulación Estocástica de PCP en Paisajes Frustrados (Lyapunov de Ensamble / Divergencia KL vs. PCP Puntual)*. Probar en Lean 4 un teorema de separación (`T32`) que acote explícitamente T12–T13 al régimen determinista o de promedio de ensamble (energía libre $F[p_t] = \langle E \rangle - T S[p_t]$ / $D_{\text{KL}}(p_t \| p_{\text{eq}})$), reconociendo que en trayectorias finitas a $T > 0$ las excursiones $\Delta\mathcal{R} > 0$ tienen probabilidad acotada por el teorema de fluctuación de Crooks/Jarzynski.
2. **`IDEA-010` / Propuesta `T33` (derivada de Exp 06 — NS2D a alto Reynolds):** *Distinción entre Persistencia de Coherencia de Fase y Flujo de Amplitud en Coarse-Graining Espectral $\Phi_k$*. Formalizar en Lean 4 (`T33`) y refinar en `theory/navier_stokes/navier_stokes.md` la separación entre estabilidad estructural de fase (autocorrelación espectral $C_{\text{low}}(t) \gg C_{\text{high}}(t)$) y transporte no-local de enstrofía hacia modos finos en cascada directa ($Z_{\text{high}}$).
