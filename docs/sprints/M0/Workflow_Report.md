# Workflow — Desarrollo autónomo

Se adoptó el ciclo de trabajo solicitado y se cerró [M0.1](M0.1_Report.md) por cumplimiento técnico. La revisión humana sigue disponible y se solicita una decisión ante las excepciones de `AGENTS.md`. El cambio afecta la gestión del proyecto, sin modificar el producto ni la arquitectura.

Se modificaron `AGENTS.md`, `PROJECT.md`, `START_HERE.md`, `ROADMAP.md`, `TESTING.md`, `docs/PROGRESS.md` y `docs/sprints/M0/M0.1_Report.md`. Se creó este informe. No hubo eliminaciones, dependencias nuevas ni cambios de código.

La primera edición por PowerShell sustituyó caracteres acentuados y falló al buscar una línea. Se recuperó el texto usando escapes Unicode y se revisaron las secciones afectadas.

## Verificación

Desde la raíz con `.\.venv\Scripts\python.exe` se ejecutaron `-m pytest -q` (2 passed, 1 warning por Starlette), `-m ruff check .` y `-m ruff format --check .` (sin errores). Los criterios de M0 y las limitaciones se detallan en el informe vinculado. Se mantiene la Definition of Done con revisión técnica del diff antes del commit local. El aprendizaje posterior no bloquea M1.
