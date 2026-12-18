# UX-003 — Desplazamiento del chat

Chat agrupa la inserción del historial y conserva el desplazamiento de la primera fila visible. Al abrir y enviar, Desktop pide ir al final. Una recepción mientras se lee arriba ofrece un botón independiente del contador privado. La comprobación de lectura sigue exigiendo foco y visibilidad.

En client/chat.py, después de recalcular el layout, se compensa la diferencia en píxeles.

```python
bar.setValue(bar.value() + self.log.visualItemRect(anchor).top() - offset)
```

Se modificaron Chat y Desktop y se creó test_scroll.py. La posición puede quedar limitada por el máximo del scrollbar cuando cambia el tamaño de la ventana. Pendiente probar con mouse y varios DPI.

## Evidencia y cierre

```powershell
$env:QT_QPA_PLATFORM='offscreen'
$env:TMP=$env:TEMP=(New-Item -ItemType Directory -Force -Path .pytest_cache\work).FullName
.\.venv\Scripts\python.exe -m ruff format client/chat.py client/desktop.py tests/test_scroll.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_scroll.py tests/test_backgrounds.py
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
git diff --cached --check
git diff --cached --stat
```

3 pruebas pasaron en 1,98 s, sin fallos. Ruff y pip check correctos. Revisión local del diff, seguridad y regresiones. Sin dependencias nuevas ni eliminaciones. Se conserva el protocolo.

Archivos de implementación y pruebas: `client/chat.py`, `client/desktop.py`, `tests/test_scroll.py`. Se crean este informe y la entrada de progreso en docs/PROGRESS.md.
