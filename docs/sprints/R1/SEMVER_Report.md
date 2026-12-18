# SEMVER — Identificación de entregas

El MVP recibe retrospectivamente v0.1.0 y R1 corresponde a v0.2.0. Se mantienen los nombres de los ejecutables y las carpetas antiguas. No se modifican el contrato HTTP/WSS, el esquema, la autenticación, las preferencias ni los identificadores de inicio automático.

## Implementación

Se crearon shared/version.py, tests/test_version.py, CHANGELOG.md, docs/VERSIONING.md y este informe. Se modificaron client/__main__.py, client/windows.py, server/admin.py, tools/build_windows.py, README.md y docs/PROGRESS.md. Sin eliminaciones ni nuevas dependencias.

El módulo compartido proporciona el número sin importar Qt ni el servidor. Ambos puntos de entrada fijan la versión de QApplication. El menú del cliente y el botón del administrador abren QMessageBox.about. El script genera los recursos nativos con PyInstaller. El historial documenta fechas de entrega solo cuando se conocen. Una prueba comprueba que la entrada más reciente coincida con la versión del producto.

~~~python
# tools/build_windows.py
output = dist / f"MSN-LAN-v{VERSION}"
~~~

La carpeta definitiva aparece tras probar los dos ejecutables. Este diseño requiere espacio temporal en el mismo volumen y evita presentar entregas parciales como finales. Windows impide reemplazar un destino creado durante la compilación mediante Path.rename. El primer intento superó ambos self-tests y falló al renombrar con WinError 5. No se pudo identificar el proceso causante. Se añadieron hasta diez reintentos de medio segundo para PermissionError, condicionados a que el destino siga libre.

## Evidencia

~~~powershell
$env:QT_QPA_PLATFORM='offscreen'
$env:TMP=$env:TEMP=(New-Item -ItemType Directory -Force -Path .pytest_cache\work).FullName
.\.venv\Scripts\python.exe -m ruff format client/windows.py server/admin.py tools/build_windows.py shared/version.py
.\.venv\Scripts\python.exe -m ruff format tests/test_version.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_version.py tests/test_windows.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_version.py
.\.venv\Scripts\python.exe tools/build_windows.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
git diff --check
git diff --cached --check
~~~

Se corrigió E402 al ubicar la definición de ROOT después de los imports. Pasaron las 13 pruebas iniciales de versión y Windows. Tras ampliar la cobertura, pasaron las 11 de versión, incluyendo bloqueo temporal, fallo previo a la entrega y colisión de destinos.

La segunda compilación terminó con éxito en dist/MSN-LAN-v0.2.0. Ambos ejecutables pasaron --self-test. FileVersion y ProductVersion dieron 0.2.0 y los campos numéricos dieron 0.2.0.0. El tercer intento se detuvo por destino existente y Compare-Object no detectó diferencias entre los SHA-256.

~~~powershell
$folder='dist/MSN-LAN-v0.2.0'
$apps=@(Get-Item "$folder/MSN-LAN-Client/MSN-LAN-Client.exe","$folder/MSN-LAN-Server/MSN-LAN-Server.exe" -ErrorAction Stop)
$apps.VersionInfo | Format-List ProductName,OriginalFilename,FileVersion,ProductVersion,FileMajorPart,FileMinorPart,FileBuildPart,FilePrivatePart
$before=($apps | Get-FileHash).Hash
.\.venv\Scripts\python.exe tools/build_windows.py
if (!$LASTEXITCODE) {throw "unexpected overwrite"}
$after=($apps | Get-FileHash).Hash
if (Compare-Object $before $after) {throw "changed"}
~~~

Cierre técnico local con 132 pruebas aprobadas en 160,47 s, Ruff correcto, 142 archivos con formato válido y pip check sin conflictos. Persisten los avisos de Starlette sobre httpx, de PyInstaller sobre tzdata y de Git sobre conversión de LF a CRLF. Pendiente revisar visualmente ambos cuadros en los ejecutables. Las pruebas Qt verificaron las acciones y el mensaje de cada diálogo mediante un doble de QMessageBox.about. Sin etiquetas, publicación ni aprobación humana del resultado.
