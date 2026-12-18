# ADR-007 — WAL durante la ejecución del servidor

Decisión técnica de M8.5 dentro de la alternativa prevista en ARCHITECTURE.md. Se conserva SQLite, el esquema v11 y un servidor por base en disco local.

## Evidencia

La [medición inicial](../sprints/M8/M8.2_Report.md) mostró colas de envío y lecturas del chat que compiten con las escrituras. En una prueba temporal, habilitar WAL sin conservar una conexión que hubiese leído la base no mejoró las escrituras. Al conservarla, el p95 local de entrega bajó de 271 a 84 ms para mensajes cada 500 ms y de 4243 a 269 ms cada 150 ms. Las cifras dependen del disco y de la carga del equipo.

## Decisión

En la prueba de carga con Uvicorn directo, una consulta de sesión falló con `database is locked` al competir con la escritura de mensajes. El ciclo de vida común de FastAPI abre `open_wal` después de la limpieza inicial y cierra la conexión tras detener el mantenimiento. Selecciona WAL y lee la versión para mantener una conexión abierta sin transacciones activas. Cada operación sigue usando su propia conexión. Así se evita cerrar la última conexión entre peticiones y repetir continuamente el trabajo de consolidar el journal. Se conserva la sincronización FULL del entorno Windows verificado y el commit previo a confirmar el mensaje.

Las ráfagas de mensajes esperan un turno de escritura con asyncio.Lock antes de ocupar un hilo. Se conserva la autorización dentro de la transacción. El bloqueo es local al proceso, según el despliegue de un solo worker del MVP.

## Consecuencias

WAL persiste en la base y usa archivos auxiliares `-wal` y `-shm`. Guardar todo el directorio en disco local privado. El panel rechaza rutas resueltas a UNC. No usar un recurso de red ni copiar la base en caliente. Las copias usan la API de SQLite, convierten la copia temporal a journal DELETE y eliminan credenciales antes de archivarla como un único archivo de base. El panel prepara siempre la base antes de arrancar. Si en desarrollo se inicia Uvicorn sin base, el arranque de salud sigue sin crearla. En ese caso WAL se habilita al reiniciar con una base ya creada.
