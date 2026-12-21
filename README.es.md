# Project MSN LAN

[English](README.md) · [Arquitectura](ARCHITECTURE.md) · [Historial de versiones](CHANGELOG.md)

Mensajería de escritorio para equipos Windows en una red local privada. Una PC aloja el servidor. Podés conversar en ventanas independientes, dejar mensajes a contactos desconectados y responder desde un aviso. Una vez instalado, el sistema funciona sin Internet. La interfaz está en español.

Este es un proyecto personal de portfolio. El código se presenta para consulta pública sin licencia de código abierto en esta revisión. Los componentes de terceros conservan [sus propios términos](THIRD_PARTY_NOTICES.md).

| Contactos y presencia | Quick Reply |
| --- | --- |
| ![Contactos de Luna por proyecto con dos mensajes de Sol sin leer](docs/screenshots/contacts.png) | ![Sol propone probar el chat sin Internet y Luna escribe una respuesta](docs/screenshots/quick-reply.png) |

Las dos capturas muestran el cliente Qt con cuentas y mensajes ficticios.

## Funcionalidades

- Registro por invitación, sesiones revocables, perfiles, avatares y grupos privados de contactos.
- Conversaciones individuales con indicador de escritura, formato de texto, zumbidos y un efecto de notificación personalizado. Los estados de disponibilidad regulan las interrupciones.
- El selector Anime Retro incluye 16 emoticones originales generados mediante IA para este proyecto.
- Historial paginado, contadores privados de mensajes sin leer y reconexión automática. El servidor comprueba los identificadores de envío para evitar duplicados durante los reintentos.
- Administración local de invitaciones, retención, copias de seguridad y recuperación.

## Arquitectura

El [cliente PySide6](client/) usa Qt Widgets y el patrón Model–View–Presenter. Signals y slots conectan las vistas con la red asíncrona. HTTPS gestiona cuentas, imágenes e historial. Un WebSocket seguro transporta mensajes y actualizaciones de presencia.

El [servidor FastAPI](server/) funciona con un único worker de Uvicorn. Valida solicitudes con Pydantic, aplica Argon2id a las contraseñas y confirma cada mensaje después de guardarlo en SQLite. La base usa WAL en disco local. Los avatares se guardan por separado. Consultá las [decisiones de arquitectura](docs/adr/) y el [código compartido](shared/).

**Alcance y límites** — Windows x64, un servidor por base y una sesión activa por cuenta. Los grupos organizan contactos. Cada conversación tiene dos participantes. TLS protege el tráfico en tránsito. No hay cifrado de extremo a extremo. Quien tenga permisos suficientes sobre el disco puede leer el historial. La retención predeterminada es de 30 días e incluye los mensajes sin leer. Protegé los backups, que pueden conservar mensajes vencidos.

## Instalación desde el código fuente

Usá CPython 3.14.8 x64 y PowerShell en la raíz de una copia limpia en cada PC de desarrollo. La descarga de paquetes requiere acceso a la red. El [archivo de bloqueo](pylock.toml) incluye las dependencias de servidor, escritorio, pruebas y compilación para esta plataforma.

~~~powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pip==26.3.1
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --no-deps -r pylock.toml
.\.venv\Scripts\python.exe -m pip check
~~~

## Ejecución en una LAN privada

1. Elegí una IPv4 privada estable y un puerto disponible. Limitá el acceso a la subred privada. Nunca reenvíes el puerto a Internet. Si usás una sola PC, utilizá `127.0.0.1` en todos los pasos.
2. Prepará una CA local de confianza y un certificado PEM de servidor con la IP exacta en el SAN. Restringí el acceso a la clave PEM sin contraseña del servidor. Mantené separada la clave privada de la CA. Abrí el panel en el equipo servidor.

~~~powershell
.\.venv\Scripts\python.exe -m server.admin
~~~

3. Creá una base en una carpeta local privada fuera del repositorio. Seleccioná el certificado y la clave del servidor, indicá dirección y puerto y pulsá **Iniciar servidor**. Usá **Crear invitación** una vez por cuenta.
4. En otra terminal exportá el perfil con el **certificado público de la CA**. Ajustá dirección, puerto y ruta del ejemplo. Elegí un archivo de salida nuevo en cada exportación.

~~~powershell
.\.venv\Scripts\python.exe -m client.profile --host 192.168.1.10 --port 8443 --ca certs/ca.pem --output conexion.json
~~~

5. Entregá el perfil por un canal confiable y las invitaciones en privado. En cada PC ejecutá `.\.venv\Scripts\python.exe -m client`. Elegí **Importar conexión**, contrastá la huella SHA-256 con el administrador por otro medio y seleccioná **Crear una cuenta**. Iniciá sesión con cuentas distintas y hacé doble clic en un contacto. Mantené activa la validación TLS.

Consultá la [guía de operación y recuperación en Windows](START_HERE.md) para la bandeja, las copias y la restauración.

## Verificación y compilación

Las pruebas TLS usan OpenSSL desde PATH o desde la instalación estándar de Git para Windows. Usá una sesión separada de PowerShell.

~~~powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest -q --tb=short
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
Remove-Item Env:QT_QPA_PLATFORM
~~~

Para compilar localmente ejecutá `.\.venv\Scripts\python.exe tools/build_windows.py`. PyInstaller genera dos carpetas en `dist/MSN-LAN-vX.Y.Z` y comprueba ambos puntos de entrada. Conservá cada carpeta completa, incluida `_internal`. La compilación se detiene si el destino existe.

**Estado de desarrollo** — [v0.2.0](docs/VERSIONING.md) es una versión experimental de portfolio para revisar el código y hacer pruebas locales. La distribución pública de ejecutables queda postergada. [Faltan pruebas](TESTING.md) sin Internet en dos equipos físicos y mediciones de rendimiento en LAN. Las pruebas locales no acreditan esos resultados.

## Proceso de desarrollo

El responsable humano define los requisitos, revisa el trabajo y decide sobre las publicaciones. OpenAI Codex asistió en la implementación, la depuración, las pruebas automatizadas y la documentación. Los [informes de desarrollo](docs/PROGRESS.md) registran la evidencia y las verificaciones manuales pendientes. El cierre técnico no implica aprobación humana.
