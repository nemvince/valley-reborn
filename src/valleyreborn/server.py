"""UDP DNS server answering local records and optionally forwarding unknown lookups."""

import socket

from dnslib import AAAA, CAA, CNAME, MX, NS, PTR, QTYPE, RR, SRV, TXT, A, DNSHeader, DNSRecord

RECORD_TYPES = ("A", "AAAA", "CNAME", "TXT", "MX", "NS", "SRV", "CAA", "PTR")


def record_value(record):
    return record.get("value", record.get("ip_address", ""))


def record_details(record):
    """Return the compact, read-only extra fields shown in the record table."""
    record_type = record["type"]
    if record_type == "MX":
        return str(record.get("priority", 10))
    if record_type == "SRV":
        return f"{record.get('priority', 0)} {record.get('weight', 0)} {record.get('port', 0)}"
    if record_type == "CAA":
        return f"{record.get('flags', 0)} {record.get('tag', 'issue')}"
    return ""


def make_rdata(record_type, value, priority=10, weight=0, port=0, flags=0, tag="issue"):
    if record_type == "A":
        return A(value)
    if record_type == "AAAA":
        return AAAA(value)
    if record_type == "CNAME":
        return CNAME(value)
    if record_type == "TXT":
        return TXT(value)
    if record_type == "MX":
        return MX(value, int(priority))
    if record_type == "NS":
        return NS(value)
    if record_type == "SRV":
        return SRV(int(priority), int(weight), int(port), value)
    if record_type == "CAA":
        return CAA(int(flags), tag, value)
    if record_type == "PTR":
        return PTR(value)
    raise ValueError(f"Unsupported record type: {record_type}")


class DNSServer:
    def __init__(self, ui_callback, state_callback=None):
        self.records = []
        self.upstream = ""
        self.port = 53
        self.ttl = 60
        self.ui_callback = ui_callback
        self.state_callback = state_callback or (lambda running: None)
        self.running = False
        self.socket = None
        self.thread = None

    def start(self):
        """Starts the DNS server in a separate thread and listens on the configured port"""
        self.running = True
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind(("0.0.0.0", self.port))
            # A timeout lets stop() interrupt recvfrom on every platform.
            self.socket.settimeout(1.0)
            self.state_callback(True)
            self.ui_callback(f"DNS server listening on port {self.port}...")
            while self.running:
                try:
                    data, addr = self.socket.recvfrom(512)
                except TimeoutError:
                    continue
                response = self.handleQuery(data)
                self.socket.sendto(response, addr)
        except Exception as e:
            if self.running:
                hint = " (port 53 requires root/administrator privileges)" if isinstance(e, PermissionError) else ""
                self.ui_callback(f"Error: {e}{hint}")
        finally:
            self.stop()

    def stop(self):
        """Stops the DNS server"""
        was_running = self.running
        self.running = False
        if self.socket:
            self.socket.close()
            self.socket = None
        if was_running:
            self.state_callback(False)
            self.ui_callback("DNS server stopped...")

    def forward(self, query):
        upstream = self.upstream.strip()
        if not upstream:
            return None
        host, _, port = upstream.partition(":")
        try:
            port = int(port) if port else 53
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(2.0)
                sock.sendto(query, (host, port))
                data, _ = sock.recvfrom(4096)
            self.ui_callback(f"Forwarded query to {host}:{port}")
            return data
        except Exception as e:
            self.ui_callback(f"Forwarding failed ({host}): {e}")
            return None

    def handleQuery(self, query):
        """Process incoming DNS queries and respond accordingly"""
        try:
            dns_query = DNSRecord.parse(query)
            qname = dns_query.q.qname
            qtype = dns_query.q.qtype
            response = dns_query.reply()
            response.header = DNSHeader(id=dns_query.header.id, qr=1, aa=1, ra=1)
            name = str(qname).rstrip(".")
            qtype_name = QTYPE.get(qtype, str(qtype))
            matched = False
            for record in self.records:
                if record["domain"] == name and record["type"] == qtype_name:
                    value = record_value(record)
                    answer = RR(
                        qname,
                        qtype,
                        rdata=make_rdata(
                            qtype_name,
                            value,
                            record.get("priority", 10),
                            record.get("weight", 0),
                            record.get("port", 0),
                            record.get("flags", 0),
                            record.get("tag", "issue"),
                        ),
                        ttl=self.ttl,
                    )
                    response.add_answer(answer)
                    matched = True
                    self.ui_callback(f"Got {qtype_name} query for {qname}, resolved to {value}")
            if matched:
                return response.pack()
            forwarded = self.forward(query)
            if forwarded is not None:
                return forwarded
            response.header.rcode = 3
            return response.pack()
        except Exception as e:
            self.ui_callback(f"Error processing query: {e}")
            return b""

    def addRecord(self, domain, value, record_type, priority=10, weight=0, port=0, flags=0, tag="issue"):
        """Add a record to the DNS server and return it"""
        record = {"domain": domain, "value": value, "type": record_type}
        if record_type == "MX":
            record["priority"] = int(priority)
        elif record_type == "SRV":
            record["priority"] = int(priority)
            record["weight"] = int(weight)
            record["port"] = int(port)
        elif record_type == "CAA":
            record["flags"] = int(flags)
            record["tag"] = tag
        self.records.append(record)
        return record
