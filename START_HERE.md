# Cómo continuar

## Ejecutar el cliente en Windows

Desde la raíz, ejecutar `.\.venv\Scripts\python.exe -m client`. El cliente puede abrirse sin servidor. Para conversar, configurar primero el [servidor HTTPS/WSS](docs/sprints/M1/M1.3_Report.md) con una CA propia y un certificado con SAN para la IP usada. Agregar `--ws websockets-sansio --ws-max-size 65536`. La dirección `127.0.0.1` solo sirve para pruebas en el mismo equipo. La configuración de red entre dos PCs se verifica en M8.

1. Generar el [archivo de conexión](docs/sprints/M4/M4.1_Report.md) con el certificado público de la CA. Compartir el archivo por un canal confiable y verificar la huella por otro medio.
2. Importar la conexión, registrar una cuenta con una [invitación local](docs/sprints/M1/M1.1_Report.md) y entrar. Usar una invitación distinta por cuenta.
3. Abrir una conversación con doble clic. Enter envía y Shift+Enter agrega una línea. Cerrar la ventana principal la oculta en la bandeja si está disponible.
4. Seleccionar **Menú → Salir** para desconectar y salir. Para revocar el token y borrar la sesión recordada, usar **Cerrar sesión**. **Menú → Iniciar con Windows** es opcional y solo cambia el inicio automático al seleccionarlo explícitamente.

## Personalizar y responder

En el chat, elegí **Fondo** para cambiar el color local. Los controles sobre el editor cambian el formato que compartís al enviar. Usá **Emoticones** o escribí atajos separados por espacios, como ` :)` y `(L)`.

En Contactos, **Avisos** permite silenciar efectos y ocultar vistas previas. Un popup muestra **Responder** sin activar el editor hasta el clic. Enter envía y Shift+Enter agrega una línea. Responder mantiene intactos el borrador del chat y su contador de no leídos. Si una interrupción oculta una respuesta en curso, abrí el chat y usá **Recuperar texto no enviado** con el editor vacío. Cerrá sesión solo después de enviar los borradores que quieras conservar.

## Recuperar una cuenta después de restaurar

Solo para cuentas bloqueadas por una restauración. El administrador verifica al titular y emite un código local en una consola privada. Sustituir la ruta y el login de ejemplo por los de la base restaurada en uso.

```powershell
.\.venv\Scripts\python.exe -m server.recovery --database data/server.sqlite --login alice
```

Entregar el código por un canal privado. Vence en una hora, admite un solo canje y emitir otro invalida el anterior. En el cliente, pulsar **Recuperar cuenta restaurada**, ingresar usuario, nueva contraseña dos veces y código. Después, iniciar sesión normalmente. No enviar códigos por el chat ni guardarlos en logs.

## Continuar el desarrollo

Abrir la raíz del proyecto en VS Code y seleccionar `.venv`. Consultar [AGENTS.md](AGENTS.md), los documentos de la raíz, los ADR y [el progreso](docs/PROGRESS.md) para identificar la primera tarea pendiente de [ROADMAP.md](ROADMAP.md).

Usar el intérprete del proyecto. Las instrucciones para reconstruir el entorno están en [pyproject.toml](pyproject.toml). Ejecutar el ciclo autónomo de AGENTS.md y verificar la [Definition of Done](TESTING.md). Los informes permiten estudiar los cambios después de cada commit local. Consultar al responsable ante los límites de autonomía. No hacer push ni publicar sin autorización.
