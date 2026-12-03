from dnslib import DNSRecord

from valleyreborn.app import DNSServer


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


def test_missing_record():
    server, _ = make_server()
    answer = query(server, "missing.local", "A")
    assert answer.header.rcode == 3
    assert not answer.rr


def test_stop_is_idempotent():
    server, states = make_server()
    server.running = True
    server.stop()
    server.stop()
    assert states == [False]
