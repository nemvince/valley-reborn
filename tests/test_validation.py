import re

from valleyreborn.validation import DOMAIN_REGEX, IPv4_REGEX, IPv6_REGEX, validate_domain, validate_record


def accepts(pattern, value):
    return re.match(pattern, value) is not None


def test_ipv4():
    assert accepts(IPv4_REGEX, "1.2.3.4")
    assert accepts(IPv4_REGEX, "255.255.255.255")
    assert not accepts(IPv4_REGEX, "1.2.3.256")
    assert not accepts(IPv4_REGEX, "1.2.3.4.5")
    assert not accepts(IPv4_REGEX, "1.2.3.4x")


def test_ipv6():
    assert accepts(IPv6_REGEX, "2001:db8::1")
    assert accepts(IPv6_REGEX, "::1")
    assert not accepts(IPv6_REGEX, "::1zz")
    assert not accepts(IPv6_REGEX, "not-an-ip")


def test_domain():
    assert accepts(DOMAIN_REGEX, "a.example.com")
    assert not accepts(DOMAIN_REGEX, "bad..x.com")
    assert not accepts(DOMAIN_REGEX, "localhost")


def test_ns_srv_caa():
    assert validate_record("NS", "ns1.example.com") is None
    assert validate_record("NS", "not-a-host") is not None
    assert validate_record("SRV", "host.example.com", 10, 5, 443) is None
    assert validate_record("SRV", "host.example.com", 10, 5, 70000) is not None
    assert validate_domain("_https._tcp.example.com", "SRV")
    assert not validate_domain("_https._tcp.example.com", "A")
    assert validate_record("CAA", "letsencrypt.org", flags=0, tag="issue") is None
    assert validate_record("CAA", "letsencrypt.org", flags=0, tag="bad tag") is not None
    assert validate_record("CAA", "letsencrypt.org", flags=300, tag="issue") is not None
