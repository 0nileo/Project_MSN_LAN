# Estrategia de calidad (preaprobada, revisable)
- Unit: reglas de negocio, autorización, retención, presencia, políticas de notificaciones, límites y validación. Reloj inyectable para probar expiración sin esperar días. Dobles solo cuando aporten valor.
- Integration: FastAPI HTTP y WebSocket con SQLite temporal real, migraciones, dos clientes, envío offline, reconexión, duplicados, sesiones revocadas, acceso indebido, backups/restauración e imágenes inválidas. Probar TLS real con certificados de test y rechazo de certificado incorrecto.
- GUI: pytest-qt para señales, formularios, actualización de contactos y Quick Reply, sin depender de red real cuando no sea necesario. Pruebas manuales de bandeja, escalado, foco, juegos y pantalla completa.
- E2E: dos PCs Windows, LAN sin Internet, instalación, reinicio servidor/router, recuperación, cambio de cuenta y certificados. Carga con 20 conexiones; documentar hardware, condiciones, método de medición, percentiles de latencia y memoria, comparar contra RNF-02. No afirmar éxito sin evidencia.
- Seguridad: prueba de usuario ajeno intentando leer/escribir conversación, falsificación de remitente, tokens inválidos, límites de login y zumbidos, archivos maliciosos o enormes, rutas de archivo y formato de texto. No usar datos reales en tests.

## Definition of Done

- Verificar los requisitos y criterios de aceptación aplicables. Ejecutar pruebas automatizadas con pytest y controles de Ruff (lint y formato) antes de cerrar cada tarea. Revisar regresiones, casos de fallo, seguridad y alcance del diff.
- Resolver fallos críticos antes de avanzar. No ocultar errores, debilitar pruebas ni imponer cobertura arbitraria. Registrar comandos, resultados, limitaciones y verificaciones pendientes con sus causas. Un criterio obligatorio pendiente impide el cierre.
- Justificar dependencias y actualizar documentación, ADR cuando corresponda, informe por tarea y `docs/PROGRESS.md`. Hacer commit local descriptivo tras la verificación. La revisión humana posterior no bloquea el avance salvo los límites establecidos en AGENTS.md.

## M8.6 — Comprobación pendiente en dos PCs Windows

Con la LAN activa y sin Internet, usar cuentas y mensajes ficticios. Registrar versión, CPU, RAM, almacenamiento, red y resultados por equipo. Excluir secretos y contenido de conversaciones.

- Instalar las dos carpetas completas, comprobar el rechazo de una CA equivocada y repetir con la correcta. Verificar registro, inicio, cambio de cuenta y revocación de la sesión anterior.
- Comprobar conversación bidireccional, lectura con foco, arrastre de contactos, bandeja, sonido, escalado, pantalla completa, estados silenciosos y respuesta rápida.
- En un entorno autorizado, interrumpir la conexión y reiniciar el servidor y el router. Verificar la recuperación sin duplicados y restaurar un backup en otra carpeta.
- Medir arranque y RAM por proceso. Registrar mediana, p95 y máximo. Para latencia entre equipos usar una referencia temporal común y documentar su precisión. Los relojes monotónicos de PCs diferentes tienen orígenes independientes. Contrastar con [RNF-02](REQUIREMENTS.md) y registrar fallos.
