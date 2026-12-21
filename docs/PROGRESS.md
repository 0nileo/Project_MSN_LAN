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

- [M3.1 — Lectura privada e historial](sprints/M3/M3.1_Report.md) implementada. La API exige IDs explícitos. En M4 el cliente deberá enviarlos solo para mensajes visibles en el chat activo con foco.
- [M3.2 — Retención e idempotencia](sprints/M3/M3.2_Report.md) implementada. Se purgan mensajes vencidos al iniciar y cada 24 horas. Los hashes de envío caducan 30 días después del vencimiento del mensaje.
- [M3.3 — Recuperación y reintentos](sprints/M3/M3.3_Report.md) completa la aceptación local de M3. Verificados el reinicio del servidor, la recuperación desde SQLite y el reintento sin duplicación.

## M4 — Desktop

- [M4.1 — Perfil LAN y red Qt](sprints/M4/M4.1_Report.md) verificada con HTTPS y WSS en loopback.
- [M4.2 — Acceso y contactos](sprints/M4/M4.2_Report.md) implementada con dos clientes Qt de prueba.
- [M4.3 — Conversaciones](sprints/M4/M4.3_Report.md) probadas en ambos sentidos.
- [M4.4 — Integración con Windows](sprints/M4/M4.4_Report.md) completa la aceptación local automatizada de M4. La interacción real con la bandeja, las credenciales, el inicio de sesión de Windows y dos PCs queda pendiente de verificación manual.

## M5 — Personalization

- [M5.1 — Cambio de contraseña](sprints/M5/M5.1_Report.md) implementado con renovación automática de sesión y conservación de los chats.
- [M5.2 — Perfil visible](sprints/M5/M5.2_Report.md) verificado con persistencia y actualización de contactos en vivo.
- [M5.3 — Avatares](sprints/M5/M5.3_Report.md) implementada y verificada localmente. 50 pruebas pasaron. Se retomó el flujo autónomo tras la revisión independiente hasta `d2f634d`.
- [M5.4 — Grupos privados](sprints/M5/M5.4_Report.md) implementada. 53 pruebas exitosas. Pendiente comprobar el gesto nativo de arrastre en Windows.
- [M5.5 — Formato compartido](sprints/M5/M5.5_Report.md) verificado con 54 pruebas. Migración SQLite v10.
- [M5.6 — Fondos privados](sprints/M5/M5.6_Report.md) completa la aceptación local de M5. 56 pruebas exitosas.

## M6 — MSN Experience

- [M6.1 — Emoticones clásicos](sprints/M6/M6.1_Report.md) verificada con 69 pruebas. Timeout WSS no reproducido al repetir.
- [M6.2 — Política de avisos, sonidos y zumbidos](sprints/M6/M6.2_Report.md) verificada con 72 pruebas. Audio simulado.
- [M6.3 — Popup y Quick Reply](sprints/M6/M6.3_Report.md) completa la aceptación local de M6 con 76 pruebas y dos verificaciones nativas de foco.

## M7 — Server Admin

- [M7.1 — Backups consistentes y rotación](sprints/M7/M7.1_Report.md) verificada con 80 pruebas. Se conservan las tres últimas copias.
- [M7.2a — Acceso tras restauración](sprints/M7/M7.2a_Report.md) implementa códigos individuales, cliente Qt y migración v11 según la [opción A aprobada](adr/006-restored-account-access.md). 85 pruebas exitosas.
- [M7.2b — Restauración local](sprints/M7/M7.2b_Report.md) completa la opción A. 91 pruebas exitosas. [Procedimiento](../START_HERE.md).
- [M7.3 — Panel local HTTPS](sprints/M7/M7.3_Report.md) verificado con 94 pruebas.
- [M7.4 — Mantenimiento desde el panel](sprints/M7/M7.4_Report.md) verificado con 95 pruebas.
- [M7.5a — Bandeja del servidor](sprints/M7/M7.5a_Report.md) verificada con 96 pruebas. Bandeja simulada y servidor HTTPS real en loopback.
- [M7.5b — Inicio opcional](sprints/M7/M7.5b_Report.md) completa la aceptación local de M7 con 101 pruebas. Registro simulado. Sin activación en Windows.

## M8 — Release

- [M8.1 — Veinte conexiones WSS](sprints/M8/M8.1_Report.md) verificadas en loopback con 40 mensajes, 40 reintentos y 102 pruebas exitosas.
- [M8.2 — Medición inicial de RNF-02](sprints/M8/M8.2_Report.md) con equipo y p95 confirmados. Arranque y memoria dentro del objetivo. La entrega superó los 200 ms en ambas series antes de M8.5.
- [M8.3 — Empaquetado e instalación](sprints/M8/M8.3_Report.md) con ambos ejecutables probados en modo offscreen. [Guía de instalación](../README.es.md) y [verificación en LAN](../TESTING.md).
- [M8.4 — Aislamiento de conversaciones](sprints/M8/M8.4_Report.md) con tres cuentas, SQLite temporal y envío por WSS. Rechazo de lectura, modificación y envío en una conversación ajena.
- [M8.5 — SQLite WAL y concurrencia](sprints/M8/M8.5_Report.md) con 104 pruebas exitosas. En loopback se midió p95 de entrega de 98,04 y 143,74 ms, arranque de 0,747 s y RAM inferior a 150 MB por proceso. Ejecutables locales en `dist/MSN-LAN-ajg4uv20`.
- **M8 abierto.** Próxima tarea M8.6, [validación en dos PCs Windows](../TESTING.md) sin Internet, con mediciones de LAN, reinicios y pruebas interactivas pendientes.

## R1 — Mejoras de experiencia

- [SEMVER — Versionado del producto](sprints/R1/SEMVER_Report.md) vincula el MVP con v0.1.0 y R1 con v0.2.0. Ambos ejecutables verificados y 132 pruebas aprobadas. Ver [historial](../CHANGELOG.md) y [política](VERSIONING.md).

El responsable informó una primera prueba funcional exitosa entre dos PCs. Quedan las demás comprobaciones manuales de M8.6.

- [UX-003 — Desplazamiento del chat](sprints/R1/UX-003_Report.md) verificada localmente.

- [UX-002 — Contraseñas y confirmación de registro](sprints/R1/UX-002_Report.md) verificada localmente.

- [UX-005a — Composición retro y avatares](sprints/R1/UX-005a_Report.md) verificada localmente.
- [R1 — Informe general](sprints/R1/R1_Report.md) con 121 pruebas aprobadas y ambos ejecutables verificados en `dist/MSN-LAN-R1-gpszmawv`. Pendiente validación manual LAN y de audio.
- [UX-001 — Burbuja local](sprints/R1/UX-001_Report.md) pendiente de autorización de redistribución pública del audio.
- [UX-004 — Anime Retro](sprints/R1/UX-004_Report.md) verificado con 16 gráficos y texto original.
- [UX-005 — Acabado del selector](sprints/R1/UX-005_Report.md) revisado al 100 % y al 150 %.

## Seguimiento de la revisión independiente hasta `d2f634d`

- [ADR-005](adr/005-direct-conversations.md) justifica la pareja canónica y delimita la migración futura de participantes.
- [M5.R1 — Recuperación de envíos fallidos](sprints/M5/M5.R1_Report.md) cubre rechazo, vencimiento y conservación del borrador.
- Revisar `client/desktop.py` al incorporar grupos y en M6. Mantener el enrutamiento de sesión en Desktop y separar políticas con estado propio, en especial notificaciones y Quick Reply. Evitar extracciones mecánicas por cantidad de líneas.

## P1 — Preparación para publicación

- [P1.5a — Temporizador en la prueba del panel](sprints/P1/P1.5a_Report.md) El fallo encontrado al validar P1 se corrigió sin tocar el servidor.
- [P1.1 — Seguridad y privacidad](sprints/P1/P1.1_Report.md) Sin secretos operativos detectados. Identidad y ruta histórica pendientes de decisión.
- [P1.2 — Recursos y licencias](sprints/P1/P1.2_Report.md) Inventario inicial. P1.6 actualiza la procedencia de Anime Retro y distingue los [pendientes de binarios](../THIRD_PARTY_NOTICES.md).
- [P1.3 — Documentación bilingüe](sprints/P1/P1.3_Report.md) Capturas con datos ficticios. M8.6 permanece en [TESTING.md](../TESTING.md).
- [P1.4 — Versionado](sprints/P1/P1.4_Report.md) Propuesta v0.2.0 en c7350f3. Sin tag ni declaración de estabilidad.
- [P1.5 — Validación final](sprints/P1/P1.5_Report.md) Instalación limpia verificada. [Revisión de publicación actualizada en P1.6](PUBLICATION_REPORT.md).
- [P1.6 — Portfolio experimental y revisión de recursos](sprints/P1/P1.6_Report.md) Anime Retro aclarado. Decisión de licencia sustituida en P1.7. Binarios postergados.
- [P1.7 — Portfolio personal sin licencia de código abierto](sprints/P1/P1.7_Report.md) Historial conservado y ejemplos con rutas relativas. Ver [condiciones de publicación](PUBLICATION_REPORT.md).
