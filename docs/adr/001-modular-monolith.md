# ADR-001 — Modular monolith
Estado: aprobado explícitamente.
Contexto: LAN doméstica, 20 conexiones objetivo, facilidad de despliegue y mantenimiento.
Decisión: una aplicación FastAPI modular, SQLite y archivos. Alternativas: monolito no modular y microservicios.
Consecuencias: operación simple, límites internos claros; fallo del proceso afecta todo. Mitigar con tests, logs y recuperación. No distribuir servicios sin necesidad demostrada.
