"""Isolated Qt processes for the explicitly invoked RNF-02 benchmark."""

import ctypes
import json
import sys
from pathlib import Path
from time import perf_counter_ns

from PySide6.QtCore import QEvent, QObject, QSettings, QTimer
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


class ProcessMemory(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32),
        ("faults", ctypes.c_uint32),
        ("peak", ctypes.c_size_t),
        ("working_set", ctypes.c_size_t),
        ("other_counters", ctypes.c_size_t * 6),
    ]


def working_set():
    api = ctypes.windll.kernel32
    api.GetCurrentProcess.restype = ctypes.c_void_p
    counters = ProcessMemory()
    counters.size = ctypes.sizeof(counters)
    if not api.K32GetProcessMemoryInfo(
        ctypes.c_void_p(api.GetCurrentProcess()), ctypes.byref(counters), counters.size
    ):
        raise ctypes.WinError()
    return counters.working_set


class FirstPaint(QObject):
    def eventFilter(self, widget, event):
        if event.type() == QEvent.Type.Paint:
            widget.removeEventFilter(self)
            QTimer.singleShot(0, self.finish)
        return False

    def finish(self):
        print(perf_counter_ns(), flush=True)
        # WindowsShell intercepts close events to keep the client running.
        QApplication.exit(0)


def settings(name):
    return QSettings(str(Path.cwd() / f"{name}.ini"), QSettings.Format.IniFormat)


def server(app, port):
    from server.admin import AdminPanel

    view = AdminPanel(settings("server"))
    view.host.setText("127.0.0.1")
    view.port.setValue(port)
    for key, name in (
        ("database", "test.sqlite"),
        ("certificate", "cert.pem"),
        ("key", "key.pem"),
    ):
        view.paths[key].setText(str(Path.cwd() / name))
    # Only the temporary test database has been selected and approved.
    view.settings.setValue("database", view.paths["database"].text())
    view.show()
    view.closed.connect(app.quit)
    view.start_server()
    view.worker.online.connect(lambda: Path("server.ready").touch())
    view.worker.failed.connect(lambda message: app.exit(1))
    return view.quit_server


def client(app, role, port, count, interval):
    from client.credentials import Credentials
    from client.desktop import Desktop
    from client.profile import Profile
    from client.views import avatar
    from client.windows import Startup, WindowsShell

    class TestCredentials:
        target = staticmethod(Credentials.target)

        def read(self, profile):
            return ""

        def forget(self, profile):
            pass

    app.setWindowIcon(avatar())
    theme = Path(__file__).resolve().parents[2] / "client" / "theme.qss"
    app.setStyleSheet(theme.read_text(encoding="utf-8"))
    desktop = Desktop(settings(role), TestCredentials())
    desktop.notifications.allowed = lambda: False
    shell = WindowsShell(desktop, Startup(settings("fake-" + role)), None)
    app.aboutToQuit.connect(desktop.shutdown)
    if role == "startup":
        desktop.signin.installEventFilter(FirstPaint(desktop.signin))
        desktop.start()
        return
    desktop.start()
    desktop.use_profile(Profile("127.0.0.1", port, Path("ca.pem").read_text()))
    desktop.signin.name.setText(role)
    desktop.signin.password.setText("test-only")
    desktop.signin.submit.click()
    peer = "bob" if role == "alice" else "alice"
    ready = QTimer(desktop, interval=50)
    sending = QTimer(desktop, interval=interval)
    times = []

    def prepare():
        if len(desktop.presence) != 20 or len(desktop.names) != 19:
            return
        ready.stop()
        chat = desktop.chat_for(peer)
        chat.show()
        Path(f"{role}.ready").touch()
        if role == "alice":
            sending.start()

    def send():
        if not Path("begin").exists():
            return
        chat = desktop.chats[peer]
        chat.input.setPlainText(f"Mensaje de prueba {len(times):03d}")
        times.append(perf_counter_ns())
        chat.send.click()
        if len(times) == count:
            sending.stop()

    def received(event):
        expected = "message.persisted" if role == "alice" else "message"
        if event["type"] != expected:
            return
        now = perf_counter_ns()
        log = desktop.chats[peer].log
        index = log.count() - 1
        if (
            index < 0
            or event["payload"]["text"] != f"Mensaje de prueba {index:03d}"
            or not log.item(index).text().endswith(event["payload"]["text"])
        ):
            print(role, "unexpected message at", index, flush=True)
            app.exit(2)
            return
        if role == "bob":
            times.append(now)
        if log.count() == count:
            Path(f"{role}.times").write_text(json.dumps(times))

    ready.timeout.connect(prepare)
    ready.start()
    sending.timeout.connect(send)
    desktop.net.received.connect(received)

    def disconnected(code):
        if desktop.recovery:
            print(role, "disconnected", code, len(times), flush=True)
            app.exit(3)

    desktop.net.disconnected.connect(disconnected)
    app.aboutToQuit.connect(shell.menu.close)
    return lambda: app.exit(0)


def main():
    role, port, count, interval = sys.argv[1:]
    app = QApplication([role])
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("MSN LAN")
    if role == "server":
        close = server(app, int(port))
    else:
        close = client(app, role, int(port), int(count), int(interval))
    samples = []
    timer = QTimer(interval=100)

    def tick():
        if Path(f"{role}.stop").exists():
            timer.stop()
            Path(f"{role}.ram").write_text(json.dumps(samples))
            close()
        elif Path("begin").exists() and not Path("end").exists():
            samples.append(working_set())

    if role != "startup":
        timer.timeout.connect(tick)
        timer.start()
    QTimer.singleShot(150000, lambda: app.exit(4))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
