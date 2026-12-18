# R1 — Informe de validación preliminar

El responsable informó una primera conversación funcional entre dos PCs en M8.6. R1 modifica la interfaz manteniendo las cuentas, configuraciones, contratos y esquema SQLite. Se conserva el patrón MVP de Qt. Sin cambios de servidor, migraciones, dependencias, certificados o ajustes del sistema.

| Tarea | Resultado |
| --- | --- |
| [UX-003](UX-003_Report.md) · aa39ef1 | Seguimiento al final, botón de mensajes nuevos y anclaje durante la paginación. |
| [UX-002](UX-002_Report.md) · ba454cc | Visibilidad individual y confirmación al crear cuentas. |
| [UX-005a](UX-005a_Report.md) · aefb428 | Composición de las tres vistas, iconos propios y dos avatares. |
| UX-001 | Pendiente recibir y revisar MP3, procedencia y licencia, recorte, WAV, integración y prueba de sonido. |
| UX-004 y terminación de UX-005 | Pendiente ZIP original con 16 gráficos y manifiesto para resolver atajos, selector, historial y escalado. |

## Compilación local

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

Probar en dos PCs con datos ficticios el scroll y las lecturas al alternar ventanas, el ojo en los cuatro flujos de contraseña, los grupos, ambos avatares y las geometrías existentes. Comprobar a distintas escalas la escritura y las barras de herramientas. Repetir las mediciones de rendimiento y las pruebas completas con los recursos definitivos. Verificar licencia antes de distribuir audio públicamente. El cierre técnico corresponde solo a la versión preliminar. R1 sigue abierto, sin push.
