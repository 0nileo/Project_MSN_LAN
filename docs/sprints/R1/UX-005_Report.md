# UX-005 — Acabado del selector

Complementa [UX-005a](UX-005a_Report.md). Se ajustó client/theme.qss para integrar la cuadrícula original de 4 × 4 con el degradado y los estados de foco. En client/emoticons.py se identificó el panel para aislar el estilo y se centraron las imágenes en la línea. En tests/test_emoticons.py se comprueban las dos dimensiones lógicas del historial. Se agregó este informe y se actualizó docs/PROGRESS.md. Sin bajas ni dependencias nuevas.

~~~python
# client/emoticons.py
fmt.setVerticalAlignment(QTextCharFormat.VerticalAlignment.AlignMiddle)
~~~

La revisión inicial mostró botones grises y emoticones elevados. Tras el ajuste se inspeccionaron las capturas dist/R1-final-chat.png y dist/R1-final-picker.png y sus variantes R1-final150 con datos ficticios. Las dos escalas muestran los 16 gráficos sin recortes y conservan espacio para el historial. Se eligió una cuadrícula con nombres accesibles y tooltips para evitar una lista vertical larga.

~~~powershell
.\.venv\Scripts\python.exe -m ruff format client/emoticons.py tests/test_emoticons.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_emoticons.py tests/test_notifications.py tests/test_scroll.py
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
git diff --cached --check
~~~

34 pruebas pasaron en 1,06 s. Ruff y pip correctos. Capturas con QWidget.grab(), Qt Windows y QT_SCALE_FACTOR=1.5 para la segunda escala. Cierre técnico local. Pendiente comprobar el cambio de monitor en vivo, el foco del menú y la experiencia real con dos PCs.
