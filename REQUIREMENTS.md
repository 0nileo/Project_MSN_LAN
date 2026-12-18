# Requisitos del MVP

## Funcionales (aprobados)
| ID | Requisito |
|---|---|
| RF-01 | Registro con código de invitación, usuario único y contraseña; sin correo real; login, logout, recordar sesión mediante token revocable. |
| RF-02 | Perfil persistente: nombre de login fijo, nombre visible editable, contraseña modificable, avatar opcional, mensaje personal opcional. |
| RF-03 | Directorio automático de todos los usuarios registrados, excepto el propio en la lista de contactos. Sin solicitudes de amistad. |
| RF-04 | Grupos privados y persistentes: crear, renombrar, eliminar, reordenar, agregar/quitar miembros y arrastrar/soltar. Un contacto puede estar en varios grupos; contactos sin grupo aparecen en Sin agrupar. Eliminar grupo no elimina usuarios. |
| RF-05 | Estados Online, No disponible, Ausente y Desconectado; sin invisible. Desconectado es determinado por servidor; Ausente inicialmente manual. No disponible acepta un motivo libre opcional, separado del mensaje personal. |
| RF-06 | Conversaciones privadas de dos participantes, simultáneas, ventanas independientes. Modelo extensible a grupos futuros, sin chats grupales en MVP. |
| RF-07 | Mensajes de texto en tiempo real, multilínea, fecha/hora, indicador de escritura, notificaciones y contador sin leer. |
| RF-08 | Historial centralizado en SQLite; carga progresiva, mensajes a desconectados y recuperación al reconectar. |
| RF-09 | Retención configurable de mensajes: 30 días por defecto, incluidos no leídos; limpieza cada 24 h y al inicio. Conversaciones, perfiles y grupos persisten. |
| RF-10 | Emoticones clásicos, zumbidos, sonidos de conexión y mensajes, notificaciones emergentes. |
| RF-11 | Fuente, tamaño, color, negrita, cursiva y subrayado compartidos como atributos de texto; fondos privados locales; preferencias individuales. |
| RF-12 | Quick Reply desde popup inferior derecho, transparencia, sin tomar foco automáticamente; responder por mismo servicio que chat. |
| RF-13 | Bandeja del sistema, cerrar ventana principal minimiza, salir explícito, inicio automático opcional del cliente, recordar posición y tamaño. |
| RF-14 | Servidor independiente en segundo plano, inicio automático opcional al iniciar Windows; ejecución manual en desarrollo. |
| RF-15 | Administración local de invitaciones, estado del servidor, configuración, backups y restauración. |

## No funcionales (aprobados)
| ID | Objetivo |
|---|---|
| RNF-01 | 20 conexiones concurrentes; no límite de cuentas. |
| RNF-02 | Entrega de mensajes <200 ms en LAN normal; arranque cliente <5 s; RAM cliente y servidor <150 MB cada uno en uso normal. Objetivos a medir, no garantías. |
| RNF-03 | Máximo 4000 caracteres por mensaje. Avatar fuente hasta 50 MB y 16 megapíxeles (ancho × alto ≤ 16 000 000), JPG/PNG/WebP/BMP, recorte, 512x512, WebP <=500 KB, avatar por defecto, sin animación. |
| RNF-04 | Optimización cliente y validación servidor de contenido, peso y dimensiones; guardar archivos en disco, referencias en SQLite; caché local e invalidación al cambiar avatar. |
| RNF-05 | Windows inicial, arquitectura ampliable a macOS/Linux. |
| RNF-06 | HTTPS/WSS con certificado validado; sin E2EE. Argon2id; tokens revocables, almacenamiento seguro del token recordado, autorización por recurso, validación de entradas, rate limiting de login y zumbidos, logs sin secretos ni contenido de chats. |
| RNF-07 | LAN únicamente; sin port forwarding ni exposición WAN. |
| RNF-08 | Reconexión automática, detección de desconexión, sincronización, reintento de envío sin duplicados, errores visibles y reautenticación cuando expira la sesión. |
| RNF-09 | Backups consistentes de SQLite y avatares cada 24 h, conservar últimos tres, procedimiento de restauración. Los mensajes expirados pueden persistir temporalmente en backups. |
| RNF-10 | Modularidad, testabilidad, separación de UI/red/lógica, configuración externa, Ruff y Pytest, decisiones justificadas. |

## Detalles de comportamiento preaprobados y revisables
- RF-14. El inicio opcional del servidor se aplica al iniciar sesión el usuario de Windows. Está desactivado por defecto. Solo el usuario puede activarlo desde el panel. Verificar la implementación con un registro simulado.
- RF-15. Restauración con opción A aprobada. Conservar contraseñas vigentes solo para cuentas cuya identidad se pueda verificar contra la base actual. Las demás quedan bloqueadas hasta que el usuario elija una nueva contraseña con un código individual, temporal y de un solo uso emitido por el administrador local. Invalidar sesiones, invitaciones y códigos anteriores. El flujo se limita a cuentas restauradas.
- RF-02. Para cambiar la contraseña se exige la actual y una sesión vigente. El cambio exitoso reemplaza el token de forma atómica y mantiene al usuario conectado con su disponibilidad y preferencia de recordar sesión. El token anterior deja de ser válido. Un rechazo por contraseña incorrecta no afecta a la sesión vigente.
- Primera conexión del cliente por archivo importable entregado por el administrador por un medio de confianza. Incluye dirección LAN, puerto y certificado público de la CA. No distribuir claves privadas ni credenciales. La configuración de confianza se limita al cliente.
- RF-07. Descontar del contador privado únicamente mensajes recibidos que se muestran en la zona visible del chat activo con foco. Recibir, sincronizar, abrir en segundo plano o ver un popup no implica lectura. El remitente no recibe confirmaciones de lectura.
- Motivo de No disponible: hasta 100 caracteres, opcional, visible mientras el estado sea No disponible, último motivo reutilizable. No se convierte en un estado nuevo.
- Una sesión activa por cuenta. Un nuevo login válido revoca la sesión anterior y pone al usuario Online. El cliente desplazado recibe un aviso y vuelve al login. Un intento fallido no revoca la sesión. La reconexión con la sesión vigente conserva la disponibilidad anterior. Offline al perder la última conexión activa de la sesión vigente.
- Retención: no devolver mensajes expirados aunque la limpieza física aún no se haya ejecutado. Los backups deben estar protegidos y la restauración volver a aplicar retención.
- RF-09 y RNF-08. Al purgar un mensaje, conservar únicamente un hash del identificador de envío combinado con el ID del remitente y su vencimiento durante 30 días adicionales desde la expiración del mensaje. Rechazar los reintentos durante ese período. No renovar el plazo al reintentar ni al limpiar tarde. Purgar los hashes vencidos en la siguiente limpieza. Pasado el plazo ya no se garantiza deduplicación.
- RNF-02. Referencia local confirmada en M8 para Windows 10 x64, Intel Core i5-8400 y 16 GB de RAM. Comparar el p95 con los límites estrictos de entrega, arranque y RAM residente por proceso. Registrar también los máximos. Medir la LAN por separado en dos PCs. Los límites de imágenes descomprimidas se detallan en RNF-03.
