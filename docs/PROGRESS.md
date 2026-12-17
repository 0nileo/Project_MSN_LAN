# Progreso de Project MSN LAN

## M0 — Project Foundation

| Tarea | Estado | Evidencia | Próximo paso |
| --- | --- | --- | --- |
| [M0.1 — Base del servidor](sprints/M0/M0.1_Report.md) | M0 completo | Reconstrucción, HTTP local, 2 pruebas exitosas con 1 advertencia y Ruff sin errores. | M1 Identity |

[Cambio de metodología](sprints/M0/Workflow_Report.md) aplicado. Los cierres técnicos habilitan commits locales y avance autónomo según AGENTS.md.

## M1 — Identity

- [M1.1 — Migración SQLite e invitaciones locales](sprints/M1/M1.1_Report.md) completada. Seis pruebas exitosas con una advertencia conocida. Ruff sin errores.
- [M1.2 — Sesión única](sprints/M1/M1.2_Report.md) implementada en el servicio de identidad. Migración, registro, Argon2id, reemplazo y expiración verificados con SQLite.
- [M1.3 — API de identidad y TLS](sprints/M1/M1.3_Report.md) completa la aceptación local de M1. Dos cuentas, autorización, sesiones e invitaciones verificadas por HTTPS. 11 pruebas exitosas y una advertencia conocida.

## M2 — Real-time

- [M2.1 — WSS autenticado](sprints/M2/M2.1_Report.md) verificado con dos clientes reales.
- [M2.2 — Mensajería privada](sprints/M2/M2.2_Report.md) verificada en ambos sentidos, con persistencia e idempotencia.
- [M2.3 — Presencia y avisos silenciosos](sprints/M2/M2.3_Report.md) completa la aceptación de M2 con dos clientes WSS locales, 15 pruebas exitosas y la advertencia conocida de Starlette.

## M3 — Persistence

Pendiente acordar cuándo se descuentan mensajes del contador de no leídos. La decisión no cambia la exclusión de recibos visibles para el remitente. M3 a M8 sin implementar. Sin autorización para push ni publicación.
