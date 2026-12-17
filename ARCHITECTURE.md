# Arquitectura
## Aprobada explícitamente
- Cliente-servidor LAN, un servidor FastAPI desplegable, SQLite y archivos.
- ADR-001: monolito modular.
- ADR-002: capas pragmáticas con principios Clean Architecture, sin abstracciones gratuitas.
- ADR-003: Model-View-Presenter pragmático con Signals & Slots de Qt; red no bloqueante y fuera de ventanas.

## Guía técnica preaprobada (revisable antes de cada implementación)
### Backend
Módulos candidatos: auth, users, contacts, messaging, presence, realtime, media, admin, maintenance, core. Consolidar si conviene. Endpoints/handlers validan contratos y delegan a servicios; servicios aplican reglas y permisos; persistencia encapsula consultas. No exponer modelos internos directamente como contratos. Inyección de dependencias, composición y repositorios cuando resuelvan problemas. Un proceso/worker inicialmente para registro de conexiones en memoria y tareas de mantenimiento únicas.

### Comunicación
HTTPS para registro, login/logout, perfil, directorio/grupos, historial paginado, avatares y administración autorizada. WSS para mensajes en vivo, confirmaciones, presencia, typing y zumbidos. Una conexión por cliente autenticado; determinar identidad desde sesión, nunca desde remitente enviado por cliente. Protocolo JSON versionado (tipo, identificador de solicitud/evento, payload), esquemas Pydantic, errores estructurados. Diseñar contrato exacto en M1/M2. No poner tokens en URLs/logs; autenticar handshake y revisar revocación/expiración de sesión activa. TLS local con CA de confianza instalada/configurada explícitamente, SAN correcto para host/IP; no desactivar verificación. HTTP sin TLS solo para pruebas locales aisladas y datos ficticios. Configurar firewall privado/subred local y dirección estable del servidor (p.ej. reserva DHCP). No abrir puertos WAN.

### Persistencia
SQLite como fuente de verdad. Candidato: SQLAlchemy 2 y Alembic, confirmar en M0/M1 frente a sqlite3 según simplicidad. Entidades conceptuales: User, Session, Invitation, ContactGroup, GroupMember, Conversation, ConversationParticipant, Message. IDs persistentes, timestamps UTC, restricciones únicas y FK. Conversación directa única por par; validar exactamente dos participantes. Grupo pertenece a dueño; miembros únicos por grupo; autorización por dueño. Mensajes autorizados solo a participantes. Persistir antes de confirmar entrega. Identificador de mensaje generado en cliente y restricción única por remitente para idempotencia; cursor estable de sincronización y paginación. Definir esquema y migraciones en cada sprint. Transacciones cortas, no bloquear event loop, considerar WAL/busy timeout tras validar. No almacenar mensajes sensibles en logs.

### Eventos y resiliencia
Heartbeat/ping-pong, backoff exponencial acotado con jitter, reintentos cancelables; estados calculados por conexiones activas. Confirmaciones de servidor distinguen persistido de recibido/leído; MVP no incluye recibos de lectura visibles al remitente. Sincronizar tras reconectar evitando huecos y duplicados. Eventos efímeros (typing, nudge, presencia) no se guardan como historial; typing expira. No prometer entrega exactamente una vez a nivel red. Definir contrato y casos de fallo antes de M2/M3.

### Cliente
Qt Widgets, QWebSocket y QNetworkAccessManager como candidatos nativos asíncronos; Presenters para ventanas complejas, servicios comunes, estado observable mediante Signals & Slots. NotificationManager centraliza política de disponibilidad/preferencias y evita duplicados. Operaciones pesadas (imágenes) fuera del hilo GUI. QSS, recursos y traducciones separados. Preferencias locales con QSettings o equivalente; token recordado en almacén seguro del SO (evaluar keyring/Windows Credential Manager); no guardar contraseña ni token en texto plano. Caché avatar por versión/hash, no guardar historial local en MVP.

### Seguridad y mantenimiento
Tokens aleatorios revocables, guardar hash del token servidor, expiración configurable, no secretos en git. Invitaciones aleatorias de uso único y expiración configurable como propuesta inicial; administración local protegida, sin permisos implícitos para cuentas normales. Argon2id mediante biblioteca mantenida. Validar peso, formato y píxeles de imágenes antes de decodificar plenamente; re-encode y quitar metadatos, nombres generados por servidor, actualización de archivo segura. Backups con API de backup SQLite y consistencia con multimedia, rotación de tres copias, restauración documentada, no incluir secretos innecesarios y proteger archivos con permisos del SO. No E2EE: administrador con acceso al disco puede leer datos. Limpieza periódica y al inicio, no ejecutarla por duplicado.

### Organización candidata
```
server/       # módulos backend y punto de entrada
client/       # ui, presenters, network, services, state, storage, notifications
shared/       # contratos de protocolo independientes de GUI/servidor
tests/        # unit, integration, gui
docs/adr/     # decisiones arquitectónicas
```
Crear solo lo necesario en cada sprint; no generar carpetas/clases vacías por cumplir un dibujo. Datos, backups, certs privados y .venv fuera de control de versiones. Ajustar layout y empaquetado en M0.
