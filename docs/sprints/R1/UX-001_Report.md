# UX-001 — Efecto de notificación personalizado

El MP3 suministrado contiene cinco transitorios separados. Al escuchar la muestra y medir silencios seleccioné el segundo (5,079 a 5,155 s). Se creó client/resources/bubble.wav con margen para el ataque y la cola. El original queda fuera del proyecto. El adjunto carece de licencia verificable. Uso local de prueba únicamente, distribución pública bloqueada hasta documentar procedencia y permiso.

En client/windows.py, NotificationAudio conserva un QSoundEffect por cliente. La condición de reproducción evita solapamientos en ráfagas a costa de agrupar sonidos muy próximos. client/__main__.py conecta la señal existente y valida el WAV en --self-test. Se mantiene la política de disponibilidad y preferencias y los dos sonidos de Windows para conexión y zumbido.

~~~python
if not self.bubble.isPlaying():
    self.bubble.play()
~~~

También se modificaron tests/test_notifications.py, tools/build_windows.py y docs/PROGRESS.md y se creó este informe. Sin bajas ni dependencias nuevas. QtMultimedia forma parte de PySide6. FFmpeg ya instalado solo se usa al preparar el WAV.

La entrada se muestra con una ruta relativa de ejemplo. El archivo de origen no se incluye en el repositorio.

~~~powershell
ffmpeg -nostdin -hide_banner -i "./sample.mp3" -af silencedetect=noise=-45dB:d=0.12 -f null -
ffmpeg -nostdin -loglevel error -n -i "./sample.mp3" -ss 5.060 -t 0.225 -ar 44100 -ac 1 -c:a pcm_s16le -map_metadata -1 client/resources/bubble.wav
.\.venv\Scripts\python.exe -m ruff format client/windows.py client/__main__.py tests/test_notifications.py tools/build_windows.py
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_notifications.py
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
git diff --cached --check
~~~

Seis pruebas pasaron en 1,16 s con Qt offscreen, incluido el doble evento simulado y la pérdida de dispositivo. Ruff y pip correctos. Cierre técnico local sujeto a la suite y empaquetado de R1. Pendiente escuchar el ejecutable en Windows con los distintos estados y preferencias.
