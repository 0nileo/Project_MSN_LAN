# UX-005a — Composición retro y avatares

Se crearon client/artwork.py y tests/test_retro.py. Se modificaron las vistas, su QSS, barra de formato, grupos, chat, enlace de avatares en Desktop y la prueba de integración. Se usaron las tres referencias históricas para estudiar densidad, degradados y ubicación de controles. Los iconos de presencia, conversación y zumbido se dibujan con QPainter y se reutilizan en memoria. No se copiaron imágenes de terceros.

En client/chat.py el historial ocupa el espacio flexible y el retrato se alinea con el primer mensaje visible.

```python
transcript.addWidget(self.log, 1)
transcript.addWidget(self.picture, 0, Qt.AlignmentFlag.AlignTop)
```

Las acciones secundarias de contactos pasan a dos filas. En el chat se conserva la barra de herramientas y se muestran ambos participantes con la caché existente. El marco del avatar utiliza 84 píxeles lógicos de ancho. Se mantienen ventanas independientes, texto plano, fuentes y fondos. El cambio de tamaño predeterminado respeta geometrías guardadas.

Se compararon capturas de datos ficticios de Windows con WA_DontShowOnScreen, escala normal y QT_SCALE_FACTOR=1.5. Una primera comparación intentó leer un archivo nuevo en la revisión vieja. Se corrigió enumerando archivos con git ls-tree de 734b9d8. La previsualización se encuentra en dist/R1-comparacion.html, fuera del repositorio versionado. El acabado del selector queda ligado a UX-004.

## Evidencia y cierre

```powershell
$env:QT_QPA_PLATFORM='offscreen'
$env:TMP=$env:TEMP=(New-Item -ItemType Directory -Force -Path .pytest_cache\work).FullName
.\.venv\Scripts\python.exe -m ruff format client/artwork.py client/chat.py client/views.py client/desktop.py client/groups.py client/formatting.py tests/test_retro.py tests/integration/test_desktop.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_retro.py tests/test_scroll.py tests/test_notifications.py tests/test_backgrounds.py tests/integration/test_desktop.py
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
git diff --cached --check
git diff --cached --stat
```

17 pruebas aprobadas en 23,96 s. Se verificaron dimensiones relativas, grupos, caché de avatar compartida, fondos, scroll, sonido simulado y Quick Reply. Ruff y pip check correctos. Revisión local del diff, seguridad y regresiones. Sin dependencias nuevas ni eliminaciones. Se conserva el protocolo.

Se modificaron `client/chat.py`, `client/views.py`, `client/desktop.py`, `client/groups.py`, `client/formatting.py`, `client/theme.qss`, `tests/integration/test_desktop.py`, UI_SPEC.md y docs/PROGRESS.md. Se creó este informe junto a los archivos nuevos indicados al inicio. Pendiente la prueba física de escalado y movimiento entre monitores.
