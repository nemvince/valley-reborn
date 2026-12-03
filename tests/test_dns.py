import socket
import threading

from dnslib import QTYPE, RR, A, DNSRecord

from valleyreborn.app import DNSServer
from valleyreborn.server import record_details


def make_server():
    states = []
    server = DNSServer(lambda message: None, states.append)
    server.addRecord("test.local", "1.2.3.4", "A")
    server.addRecord("v6.local", "2001:db8::1", "AAAA")
    return server, states


def query(server, name, qtype):
    return DNSRecord.parse(server.handleQuery(DNSRecord.question(name, qtype).pack()))


def test_ipv4():
    server, _ = make_server()
    answer = query(server, "test.local", "A")
    assert answer.header.rcode == 0
    assert [str(rr.rdata) for rr in answer.rr] == ["1.2.3.4"]


def test_ipv6():
    server, _ = make_server()
    answer = query(server, "v6.local", "AAAA")
    assert answer.header.rcode == 0
    assert [str(rr.rdata) for rr in answer.rr] == ["2001:db8::1"]


def test_cname_txt_mx_ptr():
    server, _ = make_server()
    server.addRecord("alias.local", "target.local", "CNAME")
    server.addRecord("txt.local", "hello world", "TXT")
    server.addRecord("mail.local", "mx.local", "MX", priority=10)
    server.addRecord("1.0.168.192.in-addr.arpa", "host.local", "PTR")

    assert str(query(server, "alias.local", "CNAME").rr[0].rdata) == "target.local."
    assert str(query(server, "txt.local", "TXT").rr[0].rdata) == '"hello world"'
    mx = query(server, "mail.local", "MX").rr[0].rdata
    assert mx.preference == 10 and str(mx.label) == "mx.local."
    assert str(query(server, "1.0.168.192.in-addr.arpa", "PTR").rr[0].rdata) == "host.local."


def test_ns_srv_caa():
    server, _ = make_server()
    server.addRecord("zone.local", "ns1.zone.local", "NS")
    server.addRecord("_https._tcp.local", "host.local", "SRV", priority=10, weight=5, port=443)
    server.addRecord("zone.local", "letsencrypt.org", "CAA", flags=0, tag="issue")

    ns = query(server, "zone.local", "NS")
    assert str(ns.rr[0].rdata) == "ns1.zone.local."
    srv = query(server, "_https._tcp.local", "SRV").rr[0].rdata
    assert (srv.priority, srv.weight, srv.port, str(srv.target)) == (10, 5, 443, "host.local.")
    caa = query(server, "zone.local", "CAA").rr[0].rdata
    assert (caa.flags, caa.tag, caa.value) == (0, "issue", "letsencrypt.org")


def test_multiple_values_answered_together():
    server, _ = make_server()
    server.addRecord("pool.local", "10.0.0.1", "A")
    server.addRecord("pool.local", "10.0.0.2", "A")
    answer = query(server, "pool.local", "A")
    assert [str(rr.rdata) for rr in answer.rr] == ["10.0.0.1", "10.0.0.2"]


def test_ttl_and_details():
    server, _ = make_server()
    server.ttl = 120
    server.addRecord("mail.local", "mx.local", "MX", priority=20)
    server.addRecord("_https._tcp.local", "host.local", "SRV", priority=1, weight=2, port=8443)
    server.addRecord("zone.local", "letsencrypt.org", "CAA", flags=128, tag="iodef")

    assert query(server, "mail.local", "MX").rr[0].ttl == 120
    assert record_details(server.records[-3]) == "20"
    assert record_details(server.records[-2]) == "1 2 8443"
    assert record_details(server.records[-1]) == "128 iodef"


def test_missing_record():
    server, _ = make_server()
    answer = query(server, "missing.local", "A")
    assert answer.header.rcode == 3
    assert not answer.rr


def test_forwarding():
    upstream = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    upstream.bind(("127.0.0.1", 0))
    upstream.settimeout(1.0)
    port = upstream.getsockname()[1]

    def serve():
        data, addr = upstream.recvfrom(512)
        req = DNSRecord.parse(data)
        resp = req.reply()
        resp.add_answer(RR(req.q.qname, QTYPE.A, rdata=A("9.9.9.9"), ttl=60))
        upstream.sendto(resp.pack(), addr)

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    try:
        server, _ = make_server()
        server.upstream = f"127.0.0.1:{port}"
        answer = query(server, "external.example", "A")
        assert answer.header.rcode == 0
        assert [str(rr.rdata) for rr in answer.rr] == ["9.9.9.9"]
    finally:
        upstream.close()


def test_stop_is_idempotent():
    server, states = make_server()
    server.running = True
    server.stop()
    server.stop()
    assert states == [False]


def test_backcompat_ip_address_key():
    server = DNSServer(lambda m: None)
    # old configs stored the value under ip_address
    server.records.append({"domain": "old.local", "ip_address": "5.6.7.8", "type": "A"})
    answer = query(server, "old.local", "A")
    assert [str(rr.rdata) for rr in answer.rr] == ["5.6.7.8"]
