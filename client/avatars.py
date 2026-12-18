from pathlib import Path

from PIL import Image
from PySide6.QtCore import (
    QFile,
    QIODevice,
    QObject,
    QRunnable,
    QSize,
    Qt,
    QThreadPool,
    Signal,
)
from PySide6.QtGui import QIcon, QImage, QImageReader, QPixmap
from PySide6.QtWidgets import QDialog, QFileDialog, QPushButton, QSlider, QVBoxLayout

from client.views import label
from shared.avatars import (
    SIZE,
    SOURCE_BYTES,
    InvalidAvatar,
    check_size,
    decode_avatar,
    encode_avatar,
    preview,
    webp_size,
)


def load_preview(path):
    # Qt avoids Pillow's full animation canvas copies for large static WebP.
    file = QFile(str(path))
    if not file.open(QIODevice.OpenModeFlag.ReadOnly):
        raise InvalidAvatar("No se pudo abrir la imagen.")
    try:
        if file.size() > SOURCE_BYTES:
            raise InvalidAvatar("El archivo supera los 50 MB.")
        header = bytes(file.peek(30))
        if header[:4] != b"RIFF" or header[8:12] != b"WEBP":
            return preview(path)
        dimensions = webp_size(header)
        check_size(dimensions, final=False)
        reader = QImageReader(file, b"webp")
        reader.setAutoDetectImageFormat(False)
        reader.setAutoTransform(True)
        size = reader.size()
        if size.toTuple() != dimensions or reader.imageCount() != 1:
            raise InvalidAvatar("WebP inválido o animado.")
        if max(dimensions) > 1024:
            target = size.scaled(1024, 1024, Qt.AspectRatioMode.KeepAspectRatio)
            reader.setScaledSize(target.expandedTo(QSize(1, 1)))
        image = reader.read().convertToFormat(QImage.Format.Format_RGBA8888)
        if image.isNull():
            raise InvalidAvatar("WebP dañado.")
        return Image.frombytes("RGBA", image.size().toTuple(), bytes(image.constBits()))
    finally:
        file.close()


def qt_image(image):
    return QImage(
        image.tobytes(), image.width, image.height, QImage.Format.Format_RGBA8888
    ).copy()


class Crop(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Recortar avatar")
        self.canvas = label()
        self.canvas.setFixedSize(256, 256)
        self.sliders = []
        self.image = None
        column = QVBoxLayout(self)
        column.addWidget(self.canvas, 0, Qt.AlignmentFlag.AlignCenter)
        for text, start in (("Zoom", 0), ("Horizontal", 50), ("Vertical", 50)):
            control = QSlider(Qt.Orientation.Horizontal)
            control.setRange(0, 100)
            control.setValue(start)
            control.valueChanged.connect(self.refresh)
            self.sliders.append(control)
            column.addWidget(label(text))
            column.addWidget(control)
        save = QPushButton("Usar este recorte")
        save.setObjectName("primary")
        save.clicked.connect(self.accept)
        column.addWidget(save)

    def begin(self, image):
        self.image = image
        self.source = QPixmap.fromImage(qt_image(image))
        for slider, value in zip(self.sliders, (0, 50, 50), strict=True):
            slider.setValue(value)
        self.refresh()
        self.open()

    def box(self):
        w, h = self.image.size
        zoom, x, y = (slider.value() for slider in self.sliders)
        side = max(1, min(w, h) * 100 // (100 + zoom * 3))
        left, top = (w - side) * x // 100, (h - side) * y // 100
        return left, top, left + side, top + side

    def refresh(self):
        if self.image is None:
            return
        x, y, right, bottom = self.box()
        selected = self.source.copy(x, y, right - x, bottom - y)
        self.canvas.setPixmap(
            selected.scaled(
                256,
                256,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )


class Worker(QRunnable):
    def __init__(self, signal, generation, key, action):
        super().__init__()
        self.signal = signal
        self.generation = generation
        self.key = key
        self.action = action

    def run(self):
        try:
            value = self.action()
        except InvalidAvatar as exc:
            value = str(exc)
        except OSError, ValueError, MemoryError:
            value = "No se pudo procesar la imagen."
        self.signal.emit(self.generation, self.key, value)


class Avatars(QObject):
    finished = Signal(int, str, object)
    changed = Signal()
    upload = Signal(bytes)
    remove = Signal()
    download = Signal(str)

    def __init__(self, dialog):
        super().__init__(dialog)
        self.dialog = dialog
        self.crop = Crop(dialog)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.generation = 0
        self.icons = {}
        self.versions = {}
        self.pending = set()
        self.finished.connect(self.result, Qt.ConnectionType.QueuedConnection)
        dialog.choose_avatar.clicked.connect(self.choose)
        dialog.remove_avatar.clicked.connect(lambda: self.remove.emit())
        self.crop.finished.connect(self.cropped)

    def run(self, key, action):
        self.pool.start(Worker(self.finished, self.generation, key, action))

    def choose(self):
        name, _ = QFileDialog.getOpenFileName(
            self.dialog, "Elegir avatar", "", "Imagen (*.jpg *.jpeg *.png *.webp *.bmp)"
        )
        if name:
            self.select(Path(name))

    def select(self, path):
        self.dialog.choose_avatar.setEnabled(False)
        self.dialog.notice.setText("Preparando imagen…")
        self.run("preview", lambda: load_preview(path))

    def cropped(self, code):
        if code == QDialog.DialogCode.Accepted:
            image, box = self.crop.image, self.crop.box()
            self.run(
                "encode",
                lambda: encode_avatar(
                    image.resize(SIZE, Image.Resampling.LANCZOS, box=box)
                ),
            )
        else:
            self.dialog.choose_avatar.setEnabled(True)
        self.crop.image = None
        self.crop.source = QPixmap()
        self.crop.canvas.clear()

    def update_version(self, name, version):
        if self.versions.get(name) != version:
            self.icons.pop(name, None)
            self.versions[name] = version
        if version and name not in self.icons and version not in self.pending:
            self.pending.add(version)
            self.download.emit(version)

    def decoded(self, version, raw):
        def decode():
            with decode_avatar(raw) as image:
                image.thumbnail((96, 96))
                return qt_image(image)

        self.run(version, decode)

    def result(self, generation, key, value):
        if generation != self.generation:
            return
        if key not in ("preview", "encode"):
            self.pending.discard(key)
            if isinstance(value, QImage):
                for name, version in self.versions.items():
                    if version == key:
                        self.icons[name] = QIcon(QPixmap.fromImage(value))
                self.changed.emit()
        elif isinstance(value, str):
            self.dialog.notice.setText(value)
            self.dialog.choose_avatar.setEnabled(True)
        elif key == "preview":
            self.dialog.notice.clear()
            if self.dialog.isVisible():
                self.crop.begin(value)
            else:
                self.dialog.choose_avatar.setEnabled(True)
        else:
            self.upload.emit(value)

    def clear(self):
        self.generation += 1
        self.pool.clear()
        self.crop.reject()
        self.icons.clear()
        self.pending.clear()
        self.versions.clear()
        self.dialog.choose_avatar.setEnabled(True)
