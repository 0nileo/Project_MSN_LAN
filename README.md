# Project MSN LAN

[Historial de versiones](CHANGELOG.md) · [Política de versionado](docs/VERSIONING.md)

Para consultar la versión, abrí **Menú → Acerca de** en el inicio de sesión o la lista de contactos. En el panel del servidor usá **Acerca de** junto a los controles de inicio y detención.

Mensajería privada entre equipos Windows de la misma red local. El servidor guarda perfiles, grupos e historial en SQLite y los avatares en disco. El cliente permite conversar en ventanas independientes, usar emoticones y zumbidos y responder desde avisos. El funcionamiento normal es local y usa HTTPS y WSS.

**Estado de M8** · El responsable confirmó la primera conversación entre dos PCs. Se verificaron [20 conexiones locales](docs/sprints/M8/M8.1_Report.md). Tras la [primera medición](docs/sprints/M8/M8.2_Report.md) se ajustó la persistencia del servidor del panel. Consultá los [resultados con WAL](docs/sprints/M8/M8.5_Report.md). Sigue pendiente completar la matriz de M8.6 sin Internet.

**[Sprint R1](docs/sprints/R1/R1_Report.md)** · Para pruebas locales. El selector inserta atajos como `:)`, `(A)` y `(L)`. Separalos con espacios o saltos de línea. Se guardan como texto y se muestran como imágenes en el historial. Si estás leyendo mensajes anteriores, usá «Mensajes nuevos ↓» para volver al final. El aviso de mensaje usa una burbuja local y respeta las preferencias de sonido. Queda pendiente acreditar los derechos del audio antes de cualquier distribución pública.

## Instalación local en Windows x64

1. Usá una compilación de confianza. Copiá la carpeta completa `MSN-LAN-Server` a la PC que alojará el servidor y una copia de `MSN-LAN-Client` a cada PC que usará el chat. Conservá `_internal` junto a cada ejecutable. Las carpetas incluyen el intérprete de Python.
2. Elegí una IPv4 privada estable del servidor, por ejemplo `192.168.1.10`, y un puerto disponible, por ejemplo `8443`. La dirección `127.0.0.1` sirve únicamente en la misma PC. Limitá el acceso al puerto a la subred privada. Evitá reenvíos de puertos y exposición a Internet. La aplicación no configura el firewall.
3. Prepará una CA local de confianza y un certificado de servidor en PEM con esa IP en el SAN. Guardá la clave privada PEM del servidor sin contraseña en una carpeta con acceso restringido. Mantené la clave de la CA separada. El administrador debe contar con estos archivos antes de iniciar el servidor.
4. Abrí `MSN-LAN-Server.exe`, creá una base en una carpeta privada fuera de la instalación, seleccioná el certificado del servidor y su clave, y configurá la IP, el puerto y la retención. Pulsá **Iniciar servidor** y comprobá que figure activo. Mantené una única instancia sobre esa base. Creá una invitación por cuenta.
5. Desde el entorno de desarrollo, el administrador puede generar el archivo de conexión con el certificado **público** de la CA. Ajustá las rutas, la IP y el puerto del ejemplo.

```powershell
.\.venv\Scripts\python.exe -m client.profile --host 192.168.1.10 --port 8443 --ca certs/ca.pem --output conexion.json
```

6. Entregá el JSON por un medio confiable y la invitación en privado. En `MSN-LAN-Client.exe`, importá la conexión y contrastá la huella SHA-256 con el administrador por otro medio antes de aceptarla. Registrate, iniciá sesión y abrí un contacto con doble clic.
7. Probá el envío en ambos sentidos. Si falla la conexión, revisá la dirección, el puerto, el acceso desde la subred, la hora del equipo, la vigencia del certificado, su SAN y la CA importada. Mantené activa la validación TLS.

**Uso y mantenimiento** · En [START_HERE.md](START_HERE.md) se explican la bandeja, el inicio opcional, los avisos, las copias y la recuperación. La retención predeterminada es de 30 días e incluye mensajes sin leer. El administrador con acceso al disco puede leer el historial. Protegé también los backups, que pueden contener mensajes ya vencidos. Para actualizar, desactivá antes el inicio automático, cerrá ambas aplicaciones y conservá la instalación anterior y los datos hasta comprobar la nueva.

## Desarrollo y compilación

En la raíz, usá una `.venv` de CPython 3.14.8 x64 con las versiones de [pyproject.toml](pyproject.toml) y [pylock.toml](pylock.toml). La reconstrucción del entorno requiere acceso a los paquetes. Las pruebas TLS usan OpenSSL disponible en PATH o en la instalación de Git para Windows.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q --tb=short
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe tools/build_windows.py
```

El último comando genera `dist/MSN-LAN-vX.Y.Z` según [shared/version.py](shared/version.py). Se detiene si ya existe esa ruta. Antes de crear la carpeta final ejecuta ambas aplicaciones con `--self-test` en modo offscreen, con preferencias temporales. Son ejecutables locales sin firma. El administrador todavía necesita la herramienta de desarrollo para generar el JSON inicial.

## Comprobación pendiente en dos PCs

Usá cuentas y mensajes ficticios. Registrá versión, CPU, RAM, almacenamiento, conexión de red y resultados por equipo sin incluir secretos ni contenido del chat.

- Con la LAN activa y sin Internet, instalá las carpetas, probá el rechazo de una CA equivocada y repetí con la correcta. Verificá registro, inicio, cambio de cuenta y revocación de una sesión anterior.
- Comprobá conversación bidireccional, lectura con foco, arrastre de contactos, bandeja, sonido, escalado, pantalla completa, estados silenciosos y respuesta rápida.
- En un entorno de prueba autorizado, interrumpí la conexión y reiniciá el servidor y el router. Comprobá recuperación del historial y ausencia de duplicados. Probá una copia y su restauración en otro directorio.
- Medí el arranque y la RAM por proceso y registrá mediana, p95 y máximo. Para la entrega entre PCs usá una referencia temporal común y documentá su precisión. Los relojes monotónicos de PCs diferentes tienen orígenes independientes. Contrastá los resultados con [RNF-02](REQUIREMENTS.md) y registrá los fallos.

La [estrategia de pruebas](TESTING.md) y el [roadmap](ROADMAP.md) definen los criterios de cierre.
