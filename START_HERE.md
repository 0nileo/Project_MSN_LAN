# Cómo continuar

Para usar las carpetas de ejecutables de Windows, consultá la [instalación local](README.es.md). Los comandos con Python de esta guía son para desarrollo y herramientas administrativas.

Copiá la carpeta completa MSN-LAN-Server al equipo servidor y MSN-LAN-Client a cada equipo cliente. Conservá _internal junto a cada ejecutable. Para actualizar, desactivá antes el inicio automático y cerrá ambas aplicaciones. Conservá la instalación anterior y los datos hasta comprobar la nueva. Si falla la conexión revisá IP, puerto, acceso desde la subred, hora del equipo, vigencia del certificado, SAN y CA importada.

## Ejecutar el cliente en Windows

Desde la raíz, ejecutar `.\.venv\Scripts\python.exe -m client`. El cliente puede abrirse sin servidor. Para conversar, configurar primero el [servidor HTTPS/WSS](docs/sprints/M1/M1.3_Report.md) con una CA propia y un certificado con SAN para la IP usada. Si se ejecuta Uvicorn directamente, agregar `--ws websockets-sansio --ws-max-size 65536`. La dirección `127.0.0.1` solo sirve para pruebas en el mismo equipo. La configuración de red entre dos PCs se verifica en M8.

1. Generar el [archivo de conexión](docs/sprints/M4/M4.1_Report.md) con el certificado público de la CA. Compartir el archivo por un canal confiable y verificar la huella por otro medio.
2. Importar la conexión, registrar una cuenta con una [invitación local](docs/sprints/M1/M1.1_Report.md) y entrar. Usar una invitación distinta por cuenta.
3. Abrir una conversación con doble clic. Enter envía y Shift+Enter agrega una línea. Cerrar la ventana principal la oculta en la bandeja si está disponible.
4. Seleccionar **Menú → Salir** para desconectar y salir. Para revocar el token y borrar la sesión recordada, usar **Cerrar sesión**. **Menú → Iniciar con Windows** es opcional y solo cambia el inicio automático al seleccionarlo explícitamente.

## Administrar el servidor en Windows

Ejecutar `.\.venv\Scripts\python.exe -m server.admin` en el equipo servidor. El panel utiliza la .venv con dependencias de escritorio y servidor. Elegir una base de MSN LAN existente o crear una nueva dentro de una carpeta local privada. Seleccionar certificado PEM con SAN para la dirección usada y su clave privada PEM sin contraseña, protegida por permisos del sistema. Verificar la IP de la LAN, el puerto y la retención antes de pulsar **Iniciar servidor**. El valor inicial 127.0.0.1 solo admite conexiones del mismo equipo.

El panel conserva rutas y configuración tras arrancar correctamente. El botón **Detener servidor** espera el cierre de conexiones y mantenimiento. Usar un solo servidor por base. Detener la variante manual de Uvicorn antes de usar el panel. El bloqueo del panel coordina sus instancias locales, sin controlar otros procesos externos. La retención elegida desde el panel se aplica a ese servidor. La CLI independiente sigue leyendo `MSN_RETENTION_DAYS`.

El panel usa [SQLite en modo WAL](docs/adr/007-sqlite-wal.md). Mantener la base en disco local, fuera de carpetas compartidas o sincronizadas. Conservar juntos los archivos de la base, incluidos `-wal` y `-shm` si existen. No borrarlos ni trasladar el archivo SQLite aislado. Para obtener una copia consistente usar **Crear backup**.

Con el servidor activo, **Crear invitación** emite una invitación de 24 horas. **Emitir código** requiere verificar primero al titular de una cuenta bloqueada por restauración. Pulsar **Mostrar** en privado y entregar el secreto al titular por un canal seguro. El campo se limpia después de un minuto. El botón **Crear backup** genera una copia verificada y muestra la ruta.

Para restaurar desde el panel, detener el servidor, revisar la retención, pulsar **Restaurar** y elegir el ZIP local de confianza y la carpeta privada que recibirá la nueva subcarpeta. Elegir **Usar base vigente** solo si la base seleccionada es la actual. **Sin base vigente** bloquea todas las cuentas hasta recuperar el acceso. Una vez completado el proceso, verificar la ruta nueva y pulsar **Iniciar servidor**. La configuración guardada cambia después de arrancar. La sección de restauración por consola detalla las mismas precauciones.

Cuando Windows ofrece bandeja del sistema, cerrar el panel oculta la ventana y limpia el código visible. El servidor sigue activo. Pulsar el icono para volver al panel o elegir **Detener y salir** para finalizar. Sin bandeja, cerrar el panel también detiene el servidor tras finalizar los trabajos pendientes.

### Inicio opcional del servidor

Después del primer arranque correcto, el panel permite marcar **Iniciar el servidor al entrar en Windows**. Está desmarcado por defecto. Solo afecta al usuario actual y es independiente del cliente. Al entrar en la sesión de Windows se usa la última configuración guardada correctamente. Con bandeja disponible el servidor queda en segundo plano. Si el arranque falla o falta la bandeja, aparece el panel.

Desmarcar la casilla desactiva futuros arranques sin detener la instancia activa. Desactivarla antes de mover el programa o su .venv. La ejecución manual abre el panel para que el operador inicie el servidor. El arranque automático requiere que el usuario entre en Windows y que la IP configurada ya esté disponible.

## Personalizar y responder

En el chat, elegí **Fondo** para cambiar el color local. Los controles sobre el editor cambian el formato que compartís al enviar. Usá **Emoticones** o escribí atajos separados por espacios, como ` :)` y `(L)`.

En Contactos, **Avisos** permite silenciar efectos y ocultar vistas previas. Un popup muestra **Responder** sin activar el editor hasta el clic. Enter envía y Shift+Enter agrega una línea. Responder mantiene intactos el borrador del chat y su contador de no leídos. Si una interrupción oculta una respuesta en curso, abrí el chat y usá **Recuperar texto no enviado** con el editor vacío. Cerrá sesión solo después de enviar los borradores que quieras conservar.

## Restaurar en un directorio nuevo

1. Detener el servidor y cualquier proceso que escriba en su base. Usar únicamente el ZIP original de confianza del servidor y un directorio padre privado con espacio para SQLite, los avatares y la compactación. Los ZIP no están firmados ni cifrados. El servidor crea copias bajo `backups/<nombre de base>/` junto a SQLite. Desde v11 se excluyen también hashes de contraseña y códigos.
2. Elegir una carpeta de destino que todavía no exista. En estos ejemplos, sustituir la ruta del ZIP, la base vigente y el destino por los correspondientes. Configurar `MSN_RETENTION_DAYS` con la retención del servidor antes de restaurar. El valor predeterminado es 30.

```powershell
.\.venv\Scripts\python.exe -m server.restore --backup data/backups/server.sqlite/msn-00000000000000000000.zip --destination data/restaurado --current data/server.sqlite
```

3. Usar `--current` solo con la base vigente y confiable. La verificación de integridad no detecta una copia obsoleta de esa misma base. Si se perdió, está dañada o hay dudas sobre su procedencia, reemplazar `--current data/server.sqlite` por `--without-current`. En ese caso todas las cuentas requieren código, igual que al recuperar un ZIP v10.
4. Revisar la lista de usuarios pendientes. La base original sigue intacta. El directorio nuevo contiene el estado del backup con la retención aplicada y las credenciales verificables actuales. Los cambios de datos y las altas posteriores al backup no se importan. No levantar dos servidores con estas bases.
5. Para usar la restauración, configurar `$env:MSN_DATABASE='data/restaurado/server.sqlite'` en la consola de arranque y usar el servidor HTTPS habitual. Comprobar el acceso, los grupos, el historial y los avatares. Emitir nuevas invitaciones si se necesitan. Emitir los códigos sobre la **base restaurada**. Conservar la base anterior protegida hasta verificar el resultado.

## Recuperar una cuenta después de restaurar

Solo para cuentas bloqueadas por una restauración. El administrador verifica al titular y emite un código local en una consola privada. Sustituir la ruta y el login de ejemplo por los de la base restaurada en uso.

```powershell
.\.venv\Scripts\python.exe -m server.recovery --database data/restaurado/server.sqlite --login alice
```

Entregar el código por un canal privado. Vence en una hora, admite un solo canje y emitir otro invalida el anterior. En el cliente, pulsar **Recuperar cuenta restaurada**, ingresar usuario, nueva contraseña dos veces y código. Después, iniciar sesión normalmente. No enviar códigos por el chat ni guardarlos en logs.

## Continuar el desarrollo

Abrir la raíz del proyecto en VS Code y seleccionar `.venv`. Consultar [AGENTS.md](AGENTS.md), los documentos de la raíz, los ADR y [el progreso](docs/PROGRESS.md) para identificar la primera tarea pendiente de [ROADMAP.md](ROADMAP.md).

Usar el intérprete del proyecto. Las instrucciones para reconstruir el entorno están en [pyproject.toml](pyproject.toml). Ejecutar el ciclo autónomo de AGENTS.md y verificar la [Definition of Done](TESTING.md). Los informes permiten estudiar los cambios después de cada commit local. Consultar al responsable ante los límites de autonomía. No hacer push ni publicar sin autorización.
