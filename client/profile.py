import argparse
import hashlib
import ipaddress
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from PySide6.QtNetwork import QSslCertificate, QSslConfiguration, QSslSocket

MAX_SIZE = 65536


@dataclass(frozen=True)
class Profile:
    host: str
    port: int
    ca_pem: str

    def __post_init__(self):
        if type(self.port) is not int or not 1 <= self.port <= 65535:
            raise ValueError("Puerto inválido")
        if not isinstance(self.host, str) or not isinstance(self.ca_pem, str):
            raise ValueError("Perfil inválido")
        address = ipaddress.IPv4Address(self.host)
        if not address.is_loopback and not any(
            address in ipaddress.ip_network(prefix)
            for prefix in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        ):
            raise ValueError("Se requiere una IPv4 de la LAN")
        if (
            not re.fullmatch(
                r"-----BEGIN CERTIFICATE-----\s+[a-zA-Z0-9+/=\s]+"
                r"-----END CERTIFICATE-----\s*",
                self.ca_pem,
            )
            or self.certificate.isNull()
        ):
            raise ValueError("Se requiere un único certificado público PEM")

    @property
    def certificate(self) -> QSslCertificate:
        return QSslCertificate(self.ca_pem.encode("ascii"))

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(bytes(self.certificate.toDer())).hexdigest()

    def tls(self) -> QSslConfiguration:
        config = QSslConfiguration.defaultConfiguration()
        config.setCaCertificates([self.certificate])
        config.setPeerVerifyMode(QSslSocket.PeerVerifyMode.VerifyPeer)
        return config

    @classmethod
    def read(cls, path: Path):
        with path.open("rb") as stream:
            data = stream.read(MAX_SIZE + 1)
        if len(data) > MAX_SIZE:
            raise ValueError("El archivo es demasiado grande")
        obj = json.loads(data.decode("utf-8-sig"))
        if not isinstance(obj, dict) or set(obj) != {"host", "port", "ca_pem"}:
            raise ValueError("Formato de conexión inválido")
        return cls(**obj)

    def save(self, path: Path):
        data = json.dumps(asdict(self), indent=2)
        if len(data) > MAX_SIZE:
            raise ValueError("El archivo es demasiado grande")
        with path.open("x", encoding="utf-8") as stream:
            stream.write(data)


def main():
    parser = argparse.ArgumentParser(description="Exportar la conexión LAN pública")
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--ca", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        profile = Profile(args.host, args.port, args.ca.read_text(encoding="ascii"))
        profile.save(args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print("SHA-256", profile.fingerprint)


if __name__ == "__main__":
    from PySide6.QtCore import QCoreApplication

    app = QCoreApplication([])
    main()
