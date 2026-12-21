# Extensión Normativa de `SPEC_FORMAL.md` (`IDEA-008`)

Este anexo registra los tres refinamientos arquitectónicos derivados de auditar `theory/incremento_contextual/incremento_contextual.md` y `theory/cadenas_ice/cadenas_ice.md`, **sin agregar axiomas ni operadores primitivos nuevos** al núcleo de ECIT ($\Psi$, $\Phi$ y PCP permanecen intactos):

1. **Separación entre dinámica horizontal (intra-nivel) y vertical (inter-nivel):**
   - **Horizontal (nivel $n$ fijo):** las transiciones orden–desorden ($`\Omega(t) = 1 - S(C|I)/S_{\max} \in [0, 1]`$, T31a) se modelan por deformación paramétrica de los campos contextuales $`\phi_i(t; \lambda)`$ seguida de relajación por PCP ($\frac{d\Omega}{dt} = -\Omega'\mathcal{R}'$, T31b). Se descarta explícitamente $\Theta$ como operador primitivo redundante.
   - **Vertical ($n \to n+1$):** reservado exclusivamente a $\Psi$ (síntesis emergente y promoción $`E_n \mapsto I_{n+1}`$) y $\Phi$ (recontextualización $`C_{n+1} = \Phi(E_n, C_{\text{macro}})`$).
2. **Dos regímenes de operación de $\Phi$:**
   - **Homeomórfico ($`\Omega > \Omega_{\min}`$):** preserva la topología estructural del nivel inferior.
   - **Isotrópico ($\Omega \approx 0$):** promedia microestados (validado numéricamente vía bloques de Kadanoff en `exp01_kadanoff_phi`).
3. **Topología de la recursión $\mathrm{ICE}(n)$:**
   - La jerarquía recursiva está acotada superiormente bajo crecimiento multiplicativo de $\mathcal{R}$ ($`N \le \ln(\mathcal{R}_c/\mathcal{R}_0)/\ln\kappa`$, T29), preserva $\mathcal{R}$ por subsunción transitiva (T30), y admite ramificaciones en red y morfismos de retorno cíclicos $\mathrm{ICE}(N) \to \mathrm{ICE}(k)'$ ($k < N$).
