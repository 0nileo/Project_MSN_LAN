from ipaddress import IPv4Address, ip_network


def validate_host(host: str):
    address = IPv4Address(host)
    if not address.is_loopback and not any(
        address in ip_network(prefix)
        for prefix in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    ):
        raise ValueError("Se requiere una IPv4 de la LAN")
