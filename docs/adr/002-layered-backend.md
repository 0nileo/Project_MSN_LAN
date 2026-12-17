# ADR-002 — Pragmatic layered backend
Estado: aprobado explícitamente.
Decisión: handlers/endpoints, servicios y persistencia con principios Clean Architecture. Preferir composición e inyección de dependencias donde ayuden; no exigir interfaces ni patrones por obligación. Alternativas: Clean estricta, hexagonal estricta, lógica en endpoints.
Consecuencias: separación y testabilidad con menor ceremonia; cuidar dependencias entre módulos y revisar límites según código real.
