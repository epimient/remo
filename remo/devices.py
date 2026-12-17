"""Saved TVs and LAN discovery of devices with network ADB open (port 5555)."""
import ipaddress
import json
import os
import socket
from concurrent.futures import ThreadPoolExecutor

STORE = os.path.join(os.path.expanduser("~"), ".config", "tv-remote", "devices.json")


def load():
    """[{host, port, name}] most recent first."""
    try:
        with open(STORE) as f:
            data = json.load(f)
        return [d for d in data if isinstance(d, dict) and d.get("host")]
    except (OSError, ValueError):
        return []


def remember(host, port, name=""):
    items = [d for d in load() if (d["host"], d.get("port", 5555)) != (host, port)]
    items.insert(0, {"host": host, "port": port, "name": name})
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(items[:20], f, indent=2)
    os.replace(tmp, STORE)  # atomic: a crash never leaves a half-written list


def forget(host, port):
    items = [d for d in load() if (d["host"], d.get("port", 5555)) != (host, port)]
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    with open(STORE, "w") as f:
        json.dump(items, f, indent=2)


def local_networks():
    """/24 networks of this computer's IPv4 addresses (default route first)."""
    nets = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))  # no packet is sent; just picks the outgoing interface
        nets.append(ipaddress.ip_network(s.getsockname()[0] + "/24", strict=False))
        s.close()
    except OSError:
        pass
    return nets


def _open(host, port, timeout):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return host
    except OSError:
        return None


def scan(port=5555, timeout=0.4):
    """Hosts on the local /24 with `port` open. ~3 s for 254 hosts."""
    hosts = [str(h) for net in local_networks() for h in net.hosts()]
    with ThreadPoolExecutor(max_workers=64) as pool:
        return [h for h in pool.map(lambda h: _open(h, port, timeout), hosts) if h]


def parse_target(text):
    """'192.168.1.5', '192.168.1.5:5555' -> (host, port); None if invalid."""
    text = text.strip()
    host, _, port = text.partition(":")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if not host or " " in host:
            return None
    if port and not port.isdigit():
        return None
    return host, int(port or 5555)


assert parse_target("192.168.1.5") == ("192.168.1.5", 5555)
assert parse_target("10.0.0.2:5556") == ("10.0.0.2", 5556)
assert parse_target("") is None and parse_target("1.2.3.4:x") is None
