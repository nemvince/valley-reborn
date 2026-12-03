"""Domain, IP address and record value formats accepted by the record editor."""

import re

DOMAIN_REGEX = r"^(?!-)(?!.*-$)(?!.*\.\.)(?!\.\.)([A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,}$"
# SRV owner names use _service._proto labels, which the plain domain rule rejects.
SERVICE_DOMAIN_REGEX = r"^(?!-)(?!.*-$)(?!.*\.\.)(?!\.\.)([A-Za-z0-9_-]{1,63}\.)+[A-Za-z]{2,}$"
# Anchored ($): callers use re.match, which would otherwise accept "1.2.3.256".
# IPv6 is one wrapped group, or only its first branch would be anchored.
IPv4_REGEX = r"^((25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])\.){3,3}(25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])$"
IPv6_REGEX = r"^(([0-9a-fA-F]{1,4}:){7,7}[0-9a-fA-F]{1,4}|([0-9a-fA-F]{1,4}:){1,7}:|([0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}|([0-9a-fA-F]{1,4}:){1,5}(:[0-9a-fA-F]{1,4}){1,2}|([0-9a-fA-F]{1,4}:){1,4}(:[0-9a-fA-F]{1,4}){1,3}|([0-9a-fA-F]{1,4}:){1,3}(:[0-9a-fA-F]{1,4}){1,4}|([0-9a-fA-F]{1,4}:){1,2}(:[0-9a-fA-F]{1,4}){1,5}|[0-9a-fA-F]{1,4}:((:[0-9a-fA-F]{1,4}){1,6})|:((:[0-9a-fA-F]{1,4}){1,7}|:)|fe80:(:[0-9a-fA-F]{0,4}){0,4}%[0-9a-zA-Z]{1,}|::(ffff(:0{1,4}){0,1}:){0,1}((25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])\.){3,3}(25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])|([0-9a-fA-F]{1,4}:){1,4}:((25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])\.){3,3}(25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9]))$"

HOSTNAME_TYPES = ("CNAME", "PTR", "MX", "NS")


def _number_in_range(value, low, high):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return False
    return low <= number <= high


def validate_domain(domain, record_type=None):
    """Return True when the owner domain is valid for this record type."""
    pattern = SERVICE_DOMAIN_REGEX if record_type == "SRV" else DOMAIN_REGEX
    return re.match(pattern, domain) is not None


def validate_record(record_type, value, priority=None, weight=None, port=None, flags=None, tag=None):
    """Return an error message, or None when the value is valid."""
    value = (value or "").strip()
    if not value:
        return "Please provide a value."
    if record_type == "A":
        if not re.match(IPv4_REGEX, value):
            return "Invalid IPv4 address format."
    elif record_type == "AAAA":
        if not re.match(IPv6_REGEX, value):
            return "Invalid IPv6 address format."
    elif record_type in HOSTNAME_TYPES:
        target = value.rstrip(".")
        if not re.match(DOMAIN_REGEX, target):
            return "Invalid hostname format."
        if record_type == "MX" and not _number_in_range(priority, 0, 65535):
            return "MX priority must be between 0 and 65535."
    elif record_type == "SRV":
        if not re.match(DOMAIN_REGEX, value.rstrip(".")):
            return "Invalid SRV target hostname."
        if not _number_in_range(priority, 0, 65535):
            return "SRV priority must be between 0 and 65535."
        if not _number_in_range(weight, 0, 65535):
            return "SRV weight must be between 0 and 65535."
        if not _number_in_range(port, 0, 65535):
            return "SRV port must be between 0 and 65535."
    elif record_type == "CAA":
        if not _number_in_range(flags, 0, 255):
            return "CAA flags must be between 0 and 255."
        if not re.match(r"^[A-Za-z][A-Za-z0-9]*$", (tag or "").strip()):
            return "CAA tag must be a name such as issue or iodef."
    elif record_type == "TXT":
        pass
    else:
        return f"Unsupported record type: {record_type}"
    return None
