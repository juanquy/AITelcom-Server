import ipaddress
import csv
from typing import Optional, Tuple, List


class _PrefixDB:
    def __init__(self) -> None:
        self.v4: List[Tuple[ipaddress.IPv4Network, int, str]] = []
        self.v6: List[Tuple[ipaddress.IPv6Network, int, str]] = []

    def load_csv(self, path: str) -> None:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                for row in csv.reader(f):
                    if not row or row[0].startswith('#'): continue
                    prefix = row[0].strip()
                    asn = int(row[1]) if len(row) > 1 and row[1] else 0
                    name = row[2].strip() if len(row) > 2 else ''
                    net = ipaddress.ip_network(prefix, strict=False)
                    if isinstance(net, ipaddress.IPv4Network):
                        self.v4.append((net, asn, name))
                    else:
                        self.v6.append((net, asn, name))
            # sort longest prefix first for longest-match
            self.v4.sort(key=lambda x: x[0].prefixlen, reverse=True)
            self.v6.sort(key=lambda x: x[0].prefixlen, reverse=True)
        except FileNotFoundError:
            pass

    def resolve(self, ip: str) -> Optional[Tuple[int, str]]:
        try:
            addr = ipaddress.ip_address(ip)
        except Exception:
            return None
        if isinstance(addr, ipaddress.IPv4Address):
            for net, asn, name in self.v4:
                if addr in net:
                    return asn, name
        else:
            for net, asn, name in self.v6:
                if addr in net:
                    return asn, name
        return None


_DB = _PrefixDB()


def load_prefix_db(path: str) -> None:
    _DB.load_csv(path)


def ip_to_asn(ip: str) -> Optional[Tuple[int, str]]:
    return _DB.resolve(ip)

