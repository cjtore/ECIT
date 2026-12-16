# `outlet/` — Resultados Automáticos de Verificación

Esta carpeta es escrita automáticamente por GitHub Actions (`.github/workflows/unpack-zip.yml`) tras procesar cada paquete subido a `incoming/*.zip` o cada verificación del repositorio.

## Archivos generados

- **`outlet/latest.json`**: Reporte estructurado en JSON para que cualquier agente lea el resultado (`status: "PASS" | "FAIL"`), los errores literales de Lean 4 (`lean.errors`), los axiomas auditados (`lean.audited_theorems`) y los hipervínculos rotos (`theorem_links.broken_links`), pudiendo corregir y reenviar de forma recursiva.
- **`outlet/latest.md`**: Resumen legible en Markdown del último ciclo.
- **`outlet/history/<YYYYMMDD-HHMMSS>_<origen>.json`**: Bitácora histórica inmutable de cada corrida.

> No editar `outlet/latest.*` manualmente: se regeneran en cada ejecución del workflow.
