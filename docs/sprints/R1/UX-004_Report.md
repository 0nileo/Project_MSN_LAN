# UX-004 — Anime Retro

El responsable del proyecto confirmó en P1.6 que los 16 emoticones son recursos originales generados mediante IA con ChatGPT ImageGen para este proyecto. Los 48 PNG representan los mismos diseños en tres tamaños.

Se incorporó el manifiesto client/resources/emoticons.json y sus 16 PNG por directorio png_19, png_32 y png_128. Se validaron nombres, dimensiones y transparencia con zipfile y QImage. El ZIP, el atlas y el tamaño de 24 px se omiten. La primera inspección en consola falló por codificación cp932 de las tildes. La lectura explícita de UTF-8 resolvió la inspección.

client/emoticons.py construye el selector y un QStyledItemDelegate. En client/chat.py se guarda el texto íntegro de cada fila y se marca únicamente si contiene atajos independientes. Se conservan diez atajos previos. (Y) y (F) se leen literalmente por carecer de equivalente gráfico. El selector inserta el primer alias y separadores cuando hacen falta. Los avisos de client/notifications.py mantienen el texto plano. Sin cambios de persistencia, red o servidor.

~~~python
# client/emoticons.py
cursor.insertText(body[start : match.start()])
name = SHORTCUTS[match[0]]
url = QUrl("anime:" + name)
~~~

El cursor inserta imágenes locales de 19 px lógicos en el cuerpo, sin interpretar etiquetas ni descargar contenido. La cuadrícula usa 32 px. Se conserva el original de 128 px para pantallas densas. Se reutilizan imágenes en memoria y se calcula el documento de cada fila gráfica según el ancho disponible. El coste de recalcular al redimensionar requiere observación con historiales extensos.

También se actualizaron client/__main__.py para validar los 48 PNG, tools/build_windows.py para identificar R1, tests/test_emoticons.py, tests/test_notifications.py y docs/PROGRESS.md. Se agregó este informe. Sin eliminaciones ni dependencias nuevas.

~~~powershell
.\.venv\Scripts\python.exe -m ruff format client/chat.py client/emoticons.py client/notifications.py tests/test_emoticons.py tests/test_notifications.py client/__main__.py tools/build_windows.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_emoticons.py tests/test_notifications.py tests/test_scroll.py
.\.venv\Scripts\python.exe -m ruff check --fix client/emoticons.py tests/test_emoticons.py
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
git diff --cached --check
~~~

Ruff detectó dos bloques de imports desordenados y corrigió ambos. Se repitieron las 34 pruebas con éxito en 1,87 s y pasaron los controles de Ruff y pip. Se observaron el selector y el historial en capturas locales. Cierre técnico individual con pruebas de alias, texto literal, URL, límites, imágenes, avisos y scroll. Quedan para R1 el paquete y la prueba manual entre equipos con versiones distintas.
