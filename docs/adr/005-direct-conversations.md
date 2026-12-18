# ADR-005 — Participantes de conversaciones directas

Decisión vigente desde M2, revisada tras el commit `d2f634d`.

RF-06 exige dos participantes y deja los chats grupales para una ampliación futura. `ConversationParticipant` en ARCHITECTURE.md es una entidad conceptual. En `server/database.py` ambos participantes se representan con dos claves foráneas obligatorias a usuarios. `server/messaging.py` ordena los IDs. `CHECK (first_id < second_id)` impide el autochat y `UNIQUE(first_id, second_id)` impide una segunda conversación al invertir el remitente. `server/history.py` comprueba pertenencia con el usuario autenticado. La prueba bidireccional en `tests/integration/test_realtime.py` verifica una sola conversación.

Una tabla de participantes por sí sola no garantiza que cada conversación directa contenga exactamente dos miembros ni evita duplicar el par en conversaciones distintas. Mantener la pareja canónica resuelve hoy ambas invariantes en SQLite sin duplicar la fuente de verdad.

La extensibilidad tiene un costo real. El esquema actual no admite un tercer participante. Si se aprueban chats grupales, una migración versionada podrá preservar los IDs de conversación y las referencias de mensajes, extraer dos filas por conversación a una relación de participantes y reservar una clave única por pareja para las directas. Habrá que revisar autorización, sincronización, destinatarios, no leídos por usuario y distribución WSS. Los grupos privados del directorio no conceden acceso a mensajes.
