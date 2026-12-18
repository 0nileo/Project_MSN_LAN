# R1 — Informe de implementación y validación local

El responsable informó una primera conversación funcional entre dos PCs en M8.6. R1 modifica la interfaz manteniendo las cuentas, configuraciones, contratos y esquema SQLite. Se conserva el patrón MVP de Qt. Sin cambios de servidor, migraciones, dependencias, certificados o ajustes del sistema.

| Tarea | Resultado |
| --- | --- |
| [UX-003](UX-003_Report.md) · aa39ef1 | Seguimiento al final, botón de mensajes nuevos y anclaje durante la paginación. |
| [UX-002](UX-002_Report.md) · ba454cc | Visibilidad individual y confirmación al crear cuentas. |
| [UX-005a](UX-005a_Report.md) · aefb428 | Composición de las tres vistas, iconos propios y dos avatares. |
| [UX-001](UX-001_Report.md) · 6411230 | Segunda burbuja del MP3, 225 ms de WAV mono, reproducida mediante QSoundEffect. Uso local. |
| [UX-004](UX-004_Report.md) · d7142c2 | 16 gráficos, 25 atajos, texto original y renderizado local con QTextCursor. |
| [UX-005](UX-005_Report.md) · 344deaf | Cuadrícula de 32 px, gráficos de 19 px alineados y capturas a dos escalas. |

## Compilación R1 para Windows

La carpeta nueva `dist/MSN-LAN-R1-gpszmawv` contiene MSN-LAN-Client y MSN-LAN-Server. Ambos ejecutables superaron --self-test desde un directorio temporal. Se conserva M8 y la vista previa. PyInstaller mantiene la advertencia de tzdata del servidor. La prueba del cliente comprueba el WAV y decodifica los PNG sin reproducir audio. Se compararon por ruta y contenido los 50 archivos de client/resources con los de MSN-LAN-Client/_internal/client/resources. Coinciden. La búsqueda de extensiones de base de datos, .key, .pfx y conexion.json en el paquete no devolvió resultados.

Los informes por tarea detallan archivos, decisiones y pruebas específicas. El cierre actualiza README.md, docs/PROGRESS.md y este informe. Sin cambios de arquitectura ni ADR nuevos. La vista comparativa local `dist/R1-final.html` enlaza capturas de antes y después con datos ficticios. Las capturas, ejecutables y archivos fuente adjuntos quedan fuera de Git.

La primera suite con los recursos dio 121 éxitos en 172,33 s. Tras el acabado visual se repitieron los comandos de compilación, suite y controles de abajo, omitiendo el caso aislado de la vista previa.

La suite final pasó las 121 pruebas en 162,40 s. Una advertencia de Starlette sobre httpx. Ruff sin errores, 137 archivos con formato correcto, pip check sin conflictos y git diff --check sin errores. Git anunció la conversión habitual de LF a CRLF. Una prueba adicional con QApplication offscreen y NotificationAudio confirmó que QSoundEffect llegó a Status.Ready con isPlaying() falso. Cierre técnico local de R1 con las comprobaciones manuales que siguen pendientes.

## Antecedentes de la vista previa · 9101d9c

Se modificó tools/build_windows.py para identificar la vista previa. Se actualizaron docs/PROGRESS.md y este nuevo informe. Los informes individuales enumeran archivos y pruebas. Sin eliminaciones. La carpeta nueva `dist/MSN-LAN-R1-preview-o8ujst85` contiene ambas aplicaciones completas. Se conserva la versión anterior. Las capturas locales comparativas están en `dist/R1-comparacion.html`.

```python
# tools/build_windows.py
output = Path(mkdtemp(prefix="MSN-LAN-R1-preview-", dir=dist))
```

```powershell
$env:QT_QPA_PLATFORM='offscreen'
$env:TMP=$env:TEMP=(New-Item -ItemType Directory -Force -Path .pytest_cache\work).FullName
.\.venv\Scripts\python.exe tools/build_windows.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/integration/test_realtime.py::test_verified_wss_and_live_revocation
.\.venv\Scripts\python.exe -m pytest -q --tb=short
if ($LASTEXITCODE) {exit $LASTEXITCODE}
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
git diff --check
git diff --cached --check
git diff --cached --stat
```

Ambos ejecutables superaron --self-test offscreen. PyInstaller informó tzdata ausente como en M8.3. Durante la compilación la primera suite tuvo 106 éxitos y un timeout de handshake WSS al rechazar un token revocado. No se estableció la causa. Sin tocar el código ni los tiempos, el caso aislado pasó en 5,24 s y la suite completa dio 107 éxitos en 171,13 s. Persiste el aviso de Starlette sobre httpx. Ruff sin errores, 133 archivos con formato correcto y pip check sin conflictos. Git informó normalización de finales de línea. Se revisaron los cambios y las extensiones de los paquetes. No se incluyeron bases ni claves del proyecto.

## Validación pendiente

1. En dos PCs sin Internet, probar el scroll y las lecturas al alternar ventanas, el ojo en los cuatro flujos de contraseña, el rechazo de confirmación distinta, los grupos, ambos avatares y las geometrías guardadas.
2. Enviar atajos y texto literal, reabrir el historial y contrastar con un cliente anterior. Verificar el foco del selector, la escritura y las barras de herramientas al cambiar de monitor.
3. Escuchar un aviso de mensaje, una ráfaga, un zumbido y una conexión. Comprobar silencio según disponibilidad, preferencias y pantalla completa.
4. Repetir las mediciones de rendimiento de M8, especialmente la memoria con QtMultimedia y el scroll con emoticones. La suite local no certifica RNF-02 en LAN.
5. Obtener la procedencia y la licencia del audio antes de distribuirlo públicamente. El archivo adjunto no las acredita. Sin push ni aprobación humana del resultado final.
