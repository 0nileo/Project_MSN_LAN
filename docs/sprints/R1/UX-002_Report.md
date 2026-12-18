# UX-002 — Contraseñas y confirmación de registro

Se crearon PasswordField y su prueba. Se actualizaron las vistas de acceso y cambio, Desktop.submit y el registro de las pruebas de integración. La acción interna conserva el campo y su límite de 256 caracteres. Al ocultarse o vaciarse, vuelve al modo protegido. La confirmación se compara localmente antes de registrar o recuperar, sin incluirla en el request.

En client/password_field.py se usa la acción nativa de Qt.

```python
self.eye = self.addAction(eye_icon(False), self.ActionPosition.TrailingPosition)
```

La primera ejecución dio siete éxitos y un fallo durante la destrucción del campo. Qt podía eliminar la acción antes de hideEvent. Se comprueba que la acción siga presente. La contraseña revelada es visible para quien mire la pantalla. Pendiente comprobar el gesto real a distintas escalas.

## Evidencia y cierre

```powershell
$env:QT_QPA_PLATFORM='offscreen'
$env:TMP=$env:TEMP=(New-Item -ItemType Directory -Force -Path .pytest_cache\work).FullName
.\.venv\Scripts\python.exe -m ruff format client/password_field.py client/views.py client/desktop.py tests/integration/test_desktop.py tests/test_password_field.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_password_field.py tests/integration/test_desktop.py
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
git diff --cached --check
git diff --cached --stat
```

8 pruebas pasaron en 22,18 s tras la corrección. Ruff y pip check correctos. Revisión local del diff, seguridad y regresiones. Sin dependencias nuevas ni eliminaciones. Se conserva el protocolo.

Archivos de implementación y pruebas: `client/password_field.py`, `client/views.py`, `client/desktop.py`, `tests/integration/test_desktop.py`, `tests/test_password_field.py`. Se crean este informe y la entrada de progreso en docs/PROGRESS.md.
