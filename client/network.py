import json

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkProxy, QNetworkRequest
from PySide6.QtWebSockets import QWebSocket

from client.profile import Profile


class Network(QObject):
    completed = Signal(str, int, object)
    received = Signal(dict)
    disconnected = Signal(int)
    tls_failed = Signal()
    transport_error = Signal()

    def __init__(self, profile: Profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.http = QNetworkAccessManager(self)
        self.socket = QWebSocket(parent=self)
        direct = QNetworkProxy(QNetworkProxy.ProxyType.NoProxy)
        self.http.setProxy(direct)
        self.socket.setProxy(direct)
        self.socket.setSslConfiguration(profile.tls())
        self.socket.setMaxAllowedIncomingMessageSize(1024 * 1024)
        self.socket.textMessageReceived.connect(self._receive)
        self.socket.disconnected.connect(self._disconnected)
        self.socket.errorOccurred.connect(self._error)
        self.socket.sslErrors.connect(self._tls_error)
        self.http.sslErrors.connect(self._tls_error)

    def _error(self, *_):
        self.transport_error.emit()

    def _tls_error(self, *_):
        self.tls_failed.emit()

    def _disconnected(self):
        self.disconnected.emit(self.socket.closeCode().value)

    def _receive(self, text: str):
        try:
            message = json.loads(text)
        except ValueError:
            self.socket.abort()
            return
        if isinstance(message, dict) and message.get("version") == 1:
            self.received.emit(message)

    def _request(self, scheme: str, path: str, token: str) -> QNetworkRequest:
        url = QUrl(f"{scheme}://{self.profile.host}:{self.profile.port}{path}")
        if url.host() != self.profile.host or url.port() != self.profile.port:
            raise ValueError("Destino inválido")
        req = QNetworkRequest(url)
        req.setSslConfiguration(self.profile.tls())
        req.setTransferTimeout(15000)
        req.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
        )
        if token:
            req.setRawHeader(b"Authorization", b"Bearer " + token.encode("ascii"))
        return req

    def request(self, path: str, token: str = "", body: dict | bytes | None = None):
        req = self._request("https", path, token)
        if body is None:
            reply = self.http.get(req)
        elif isinstance(body, bytes):
            req.setRawHeader(b"Content-Type", b"image/webp")
            reply = self.http.post(req, body)
        else:
            req.setRawHeader(b"Content-Type", b"application/json")
            reply = self.http.post(req, json.dumps(body).encode())

        def finished():
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            raw = bytes(reply.readAll())
            reply.deleteLater()
            if path.startswith("/avatars/"):
                self.completed.emit(path, status or 0, raw)
                return
            try:
                data = json.loads(raw) if raw else {}
            except ValueError:
                status, data = 0, {}
            self.completed.emit(path, status or 0, data)

        reply.finished.connect(finished)

    def open(self, token: str):
        self.socket.open(self._request("wss", "/ws", token))

    def send(self, command: dict):
        self.socket.sendTextMessage(json.dumps(command, ensure_ascii=False))
