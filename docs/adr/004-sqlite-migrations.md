# ADR-004 — Migraciones con sqlite3

Estado técnico adoptado en M1.1 dentro de las alternativas previstas en ARCHITECTURE.md.

La primera tabla requiere una modificación de esquema pequeña. Usamos `sqlite3` de Python, `PRAGMA user_version` y una transacción explícita para modificar juntos esquema y versión. La conexión habilita claves foráneas y rechaza versiones posteriores a las soportadas.

Esto evita añadir un ORM y herramientas externas. El equipo mantiene y prueba cada paso incremental. La inicialización toma un bloqueo de escritura breve. Antes de exponer operaciones concurrentes, revisar la frecuencia de inicialización y mantener el acceso síncrono fuera del event loop. Reconsiderar Alembic si la complejidad de las migraciones lo justifica.
