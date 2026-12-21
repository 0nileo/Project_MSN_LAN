# Project MSN LAN

## Visión y alcance aprobado

Desarrollo personal de portfolio. El objetivo es mostrar públicamente el código fuente para su consulta y evaluación. La versión actual se ofrece sin licencia de código abierto. Las dependencias conservan [sus propias licencias](THIRD_PARTY_NOTICES.md). El [informe de publicación](docs/PUBLICATION_REPORT.md) distingue esta intención del estado de publicación efectivo.

Aplicación de mensajería de escritorio inspirada en MSN Messenger 6.2, con mejoras modernas, para múltiples usuarios de una misma LAN. Primer despliegue: dos PCs Windows, una aloja el servidor. Objetivo de capacidad: 20 usuarios simultáneos, no un límite artificial. Sin dependencia de Internet en uso normal. Cliente y backend desacoplados; futuros clientes y diseños podrán reutilizar el servidor.

Objetivo educativo: desarrollo backend asistido por Codex, arquitectura, lectura de código, debugging, testing y revisión humana. Código y nombres técnicos en inglés; UI y documentación de aprendizaje en español.

## Gobierno del alcance
El MVP comprende M0–M8. El desarrollo autónomo sigue [AGENTS.md](AGENTS.md) y la [Definition of Done](TESTING.md). Las decisiones técnicas de detalle son revisables con evidencia. El aprendizaje y la revisión humana continúan mediante [informes y progreso](docs/PROGRESS.md) sin bloquear el desarrollo. El alcance funcional queda congelado. Las ideas nuevas pasan a BACKLOG.md y requieren autorización para incorporarse. No se necesitan microservicios, Redis, Celery ni infraestructura externa para el MVP.

## Stack
Python (preferencia 3.14, verificar compatibilidad real en M0), FastAPI, Uvicorn, Pydantic, SQLite, PySide6/Qt Widgets y QWebSocket, Pillow, Pytest, pytest-qt, httpx, Ruff, Git, PyInstaller en M8. Dependencias adicionales solo justificadas (p. ej. Argon2id, almacenamiento de credenciales y migraciones). Consultar docs/PROGRESS.md para las verificaciones realizadas.
