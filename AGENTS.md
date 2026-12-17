# Project MSN LAN — Agent instructions

Read PROJECT.md, REQUIREMENTS.md, ARCHITECTURE.md, UI_SPEC.md, ROADMAP.md, TESTING.md, BACKLOG.md and relevant docs/adr before starting. Product requirements are approved; technical defaults are provisional and may be refined with evidence. Human is product owner and reviewer; Codex implements in small tasks. Spanish explanations, English code identifiers.

## Desarrollo autónomo

- Ejecutar los requisitos aprobados de ROADMAP.md en tareas pequeñas. Antes de cada tarea, resumir plan, archivos afectados, criterios de aceptación y tradeoffs. Planificar, implementar, probar, depurar, revisar y documentar sin pedir aprobación individual. Respetar solicitudes explícitas de solo planificación.
- Resolver decisiones técnicas rutinarias siguiendo los ADR y la arquitectura aprobada. Documentar decisiones arquitectónicas efectivas en nuevos ADR cuando corresponda. Evitar sobreingeniería.
- Ejecutar pytest y Ruff antes de cerrar cada tarea. Revisar regresiones, seguridad, alcance y diff. No ocultar errores ni debilitar pruebas. Corregir los fallos críticos antes de avanzar.
- Cumplida la Definition of Done de TESTING.md, hacer un commit local descriptivo por tarea verificada. Avanzar al siguiente milestone al cumplir todos los criterios del anterior y su Definition of Done. La revisión y el aprendizaje humanos pueden realizarse después.
- Detener el desarrollo y pedir una decisión humana ante cambios arquitectónicos significativos, cambios de requisitos o ampliaciones del MVP, tecnologías o dependencias imprevistas, requisitos ambiguos o contradictorios, riesgos importantes de seguridad, operaciones destructivas o bloqueos sin solución razonable. Presentar el problema, alternativas con ventajas y desventajas y una recomendación.
- No hacer push, publicar, desplegar ni crear repositorios remotos sin autorización explícita.

## Engineering constraints
- Respect modular monolith, pragmatic layers and pragmatic Model-View-Presenter with Qt Signals & Slots. Keep network and persistence outside UI, business logic outside transport. Prefer simple idiomatic Python; use patterns only to solve real complexity. Avoid premature interfaces, generic frameworks and empty scaffolding.
- Use active project virtual environment, never change global Python or install global dependencies. Verify compatibility and justify new packages; no network access, installs or external actions beyond user-approved scope. Never disable TLS validation for normal operation.
- Keep operations within repo. Do not overwrite user changes or expose secrets. Do not modify system firewall/startup or OS trust stores without explicit approval. Never add runtime data, credentials, private certs or backups to Git.
- Validate server-side auth and permissions; avoid raw HTML rendering, token logging and blocking GUI/event loop. Use tests for failure cases and regression. Update relevant docs/ADR only for actual decisions, not theoretical possibilities.
- Report exact commands, results, failures and anything not verified. Explain what changed, why, key code paths, tradeoffs and the next task.

## Implementation Reports

A partir de M0.1, al finalizar cada tarea de implementación:

- Generar un informe Markdown en `docs/sprints/<milestone>/<task_id>_Report.md`. Para M0.1 corresponde `docs/sprints/M0/M0.1_Report.md`.
- Actualizar `docs/PROGRESS.md` con el estado real del proyecto y enlazar el informe.
- Registrar el objetivo, el alcance y la implementación realizada. Enumerar los archivos creados, modificados y eliminados.
- Explicar las decisiones arquitectónicas y justificarlas. Identificar patrones de diseño únicamente cuando se hayan utilizado.
- Documentar los errores encontrados, sus causas conocidas y las soluciones aplicadas. Indicar qué queda sin resolver.
- Registrar los comandos ejecutados y los resultados reales de las pruebas. Identificar las dependencias nuevas y justificar su incorporación.
- Documentar riesgos, limitaciones y tareas pendientes. Incluir fragmentos relevantes de código con sus rutas para facilitar la revisión humana.
- Verificar los criterios de aceptación y la Definition of Done de `TESTING.md`. Distinguir los resultados verificados de los pendientes.
- Registrar el cierre técnico según la Definition of Done sin atribuir una aprobación humana que no se haya recibido.

## Educational Approach

Redactar los informes en español y conservar en inglés los términos técnicos y los nombres de clases, funciones y variables. Facilitar el aprendizaje de arquitectura de software, lectura de código, testing, debugging y buenas prácticas de backend. Explicar cómo se relacionan las decisiones, el código y la evidencia de las pruebas.

Evitar documentación redundante. Referenciar la ubicación del código cuando sea suficiente y limitar los fragmentos a lo necesario para entender el comportamiento.
