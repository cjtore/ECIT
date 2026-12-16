# CHANGELOG_HOMOGENEIDAD — Migración a Markdown y Unificación del Corpus ECIT

Registro de las correcciones de homogeneidad y conversión a Markdown aplicadas a los 9 documentos `.tex` para la rama `v3-lean-formalization`.

## Estándares unificados aplicados a todo el corpus
- **Autor:** `César Jacinto Briatore` (con tilde) en el frontmatter YAML de todos los documentos.
- **Fechas:** fechas explícitas de versión (eliminando `\today` y campos vacíos).
- **Nombre en español:** *Teoría de Invariancia Contextual Emergente (ECIT)* en singular y término `invariancia` unificado.
- **Funcional de persistencia:** estandarizado como `$\mathcal{R}(t)$` en todo el corpus.
- **Macros personalizadas:** expandidas a LaTeX estándar compatible con el renderizado matemático de GitHub Markdown.

## Detalle por documento

### `paper/English/ecit_first_paper_en.md`
- **Origen:** `ECIT_First_paper_English/main.tex`
- Corregido falso amigo 'emergency' -> 'emergence' (11 ocurrencias)
- Corregida conjunción española 'y' -> 'and' en subtítulos en inglés
- Renombrada la segunda sección duplicada 'The ICE Triad...' -> 'Mathematical Formalization of the ICE Triad'
- Desambiguada colisión en Apéndice A3: \Psi(T, F) -> \Xi(T, F) (reservando \Psi para el Operador de Síntesis Emergente)
- Unificada notación del funcional de persistencia: R(...) -> \mathcal{R}(...) (17 ocurrencias)

### `paper/Spanish/ecit_first_paper_es.md`
- **Origen:** `ECIT_First_paper_Spanish/main.tex`
- Título estandarizado a singular: 'Teoría de Invariancia Contextual Emergente'
- Nombre de la teoría unificado en singular en el cuerpo
- Renombrada la segunda sección duplicada 'La Tríada ICE...' -> 'Formalización Matemática de la Tríada ICE'
- Desambiguada colisión en Apéndice A3: \Psi(T, F) -> \Xi(T, F) (reservando \Psi para el Operador de Síntesis Emergente)
- Unificada notación del funcional de persistencia: R(...) -> \mathcal{R}(...) (17 ocurrencias)

### `theory/fuerza_energia_campo/fuerza_energia_campo.md`
- **Origen:** `ECIT_Theory____Fuerza_Energia_Campo/main.tex`
- Estandarizado 'invarianza' -> 'invariancia' (2 ocurrencias)

### `theory/teea/teea.md`
- **Origen:** `ECIT_Theory___TEEA/main.tex`
- Unificada notación del funcional de persistencia: R(...) -> \mathcal{R}(...) (1 ocurrencias)

### `theory/navier_stokes/navier_stokes.md`
- **Origen:** `ECIT___Sobre_Navier_Stokes/main.tex`
- Unificada notación del funcional de persistencia: R(...) -> \mathcal{R}(...) (18 ocurrencias)

### `examples/principio_de_arquimedes/principio_de_arquimedes.md`
- **Origen:** `ECIT_Examples____Principio_de_Arquímedes/main.tex`
- Convertido a Markdown con frontmatter y macros expandidas sin errores estructurales adicionales.

### `examples/simbiosis_flores_colibries/simbiosis_flores_colibries.md`
- **Origen:** `ECIT_Examples___Simbiosis_Flores_y_Colibríes/main.tex`
- Corregida fórmula de tiempo relacional: \nabla I E -> \nabla_I E
- Unificada notación del funcional de persistencia: R(...) -> \mathcal{R}(...) (3 ocurrencias)

### `docs/faq/operadores_psi_phi.md`
- **Origen:** `ECIT_FAQ___Operadores_Psi_y_Phi/main.tex`
- Convertido a Markdown con frontmatter y macros expandidas sin errores estructurales adicionales.

### `docs/faq/faqs_spanish.md`
- **Origen:** `ECIT_FAQs_Spanish/main.tex`
- Nombre de la teoría unificado en singular en el cuerpo
- Estandarizado 'invarianza' -> 'invariancia' (2 ocurrencias)
