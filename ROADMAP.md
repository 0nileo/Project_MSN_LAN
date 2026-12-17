# Roadmap M0–M8
Cada milestone agrupa tareas pequeñas. Seguir el flujo autónomo y los límites de [AGENTS.md](AGENTS.md). Planificar, implementar, probar, depurar, revisar, documentar y hacer commit local por tarea verificada. Avanzar al cumplir la aceptación del milestone y la [Definition of Done](TESTING.md).

| Milestone | Entregables | Aceptación |
|---|---|---|
| M0 Foundation | Git, entorno, compatibilidad Python, configuración reproducible de dependencias, Ruff/Pytest, estructura mínima, health endpoint y test | Ejecuta localmente; lint y pruebas pasan; diff revisable. |
| M1 Identity | Usuarios, migraciones, invitaciones (CLI local inicial), Argon2id, sesiones, permisos, recordar sesión (contrato; integración GUI M4), TLS | Dos cuentas de prueba registran/login/logout; invitación y permisos verificados; TLS validado. |
| M2 Real-time | Contrato JSON, conversaciones, WSS autenticado, conexiones, mensajes, presencia/motivo, typing | Dos clientes de prueba intercambian mensajes; autorización verificada. Persistencia mínima de mensajes necesaria para confirmar entrega; robustez en M3. |
| M3 Persistence | Historial paginado, offline, unread, retención, sincronización, heartbeat, backoff, idempotencia | Reinicio/desconexión no pierde mensajes confirmados ni duplica envíos; expiración verificada. |
| M4 Desktop | Qt, login/registro, sesión segura, directorio, chat independiente, tema MSN 6.2, bandeja, inicio opcional cliente | Dos usuarios conversan desde GUI; no bloqueo de interfaz. |
| M5 Personalization | Perfiles, avatares/caché, grupos y drag/drop, formato y fondos | Preferencias y grupos privados; cambios compartidos donde corresponde. |
| M6 MSN Experience | Emoticones, zumbidos, audio, popup transparente, Quick Reply y política de presencia | Avisos y respuesta rápida correctos; no robo de foco; No disponible silencia. |
| M7 Server Admin | Administración local, invitaciones, retención, backup/restauración, ejecución en bandeja e inicio opcional | Gestionar servidor sin terminal en uso normal; restauración probada. |
| M8 Release | E2E, carga, rendimiento, seguridad, PyInstaller, instalación y README | Dos PCs reales funcionan en LAN, objetivos medidos, limitaciones documentadas. |

## M0 — primera tarea
1. Inspeccionar workspace y confirmar versión/intérprete .venv sin salir del directorio.
2. Proponer layout mínimo, manifiesto y estrategia de versiones; verificar compatibilidad Python 3.14 y dependencias necesarias de M0 antes de instalar. No instalar GUI ni empaquetado todavía salvo necesidad justificada. Si hay incompatibilidad, detener y proponer alternativa (p.ej. 3.13), no cambiar Python global.
3. Inicializar Git si no existe. Crear .gitignore, pyproject.toml, bloqueo reproducible, servidor FastAPI mínimo con GET /health y test. No auth/DB/GUI todavía.
4. Ejecutar `python -m pytest` y `python -m ruff check .`, `python -m ruff format --check .`; mostrar comandos y resultados. Proponer instrucciones de ejecución.
5. Registrar el informe y actualizar el progreso. Revisar los cambios y hacer commit local tras verificar la tarea.
