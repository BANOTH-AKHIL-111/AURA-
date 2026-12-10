import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from uuid import UUID

TAXONOMY = {
    "Network": ["Wi-Fi", "DNS", "VPN connectivity", "LAN", "Routing"],
    "Hardware": ["Mouse", "Keyboard", "USB peripheral", "Printer", "Endpoint power"],
    "Operating System": ["Update", "Boot", "Login profile", "Device driver"],
    "Software": ["Application crash", "Installation", "Configuration", "Performance"],
    "Access Management": ["Account lockout", "Authentication", "MFA", "Permissions"],
    "Email": ["Delivery", "Mail client", "Mailbox access"],
    "Database": ["Connectivity", "Query performance", "Availability"],
    "Server": ["Availability", "Service failure", "Resource saturation"],
    "Security": ["Suspicious activity", "Endpoint alert", "Policy finding"],
    "Storage": ["Capacity", "Disk failure", "File share", "Backup"],
    "Cloud Services": ["Cloud availability", "Cloud configuration", "Cloud identity"],
    "Collaboration": ["Meetings", "Messaging", "Shared workspace"],
}
MATRIX = {
    "high": {"high": "P1", "medium": "P2", "low": "P3"},
    "medium": {"high": "P2", "medium": "P3", "low": "P4"},
    "low": {"high": "P3", "medium": "P4", "low": "P4"},
}

SECRET_LINE = re.compile(
    r"(?i)\b(?:api[ _-]?key|token|password|passwd|client[ _-]?secret|authorization)\s*[:=][^\r\n,;]+"
)
IDENTIFIERS = re.compile(
    r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"
    r"|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b"
    r"|\b(?:bearer\s+[\w.-]{12,}|AIza[\w-]{25,}|sk-[\w-]{16,})\b"
    r"|\b(?:\+?\d[ .()-]?){9,15}\d\b"
    r"|\b[A-Z0-9_.-]+\\[A-Z0-9_.-]+\b"
)
PRIVATE_KEY = re.compile(r"-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|\Z)", re.S)
SENSITIVE_CONTEXT = re.compile(
    r"(?im)\b(?:full name|requester|reported by|employee id|user id|username|phone|contact|hostname)\s*[:=]\s*[^\r\n,;]+"
)


def redact(text: str | None, limit: int = 4000) -> str:
    if not text:
        return ""
    cleaned = PRIVATE_KEY.sub("[redacted key]", text)
    cleaned = SECRET_LINE.sub("[redacted credential]", cleaned)
    cleaned = SENSITIVE_CONTEXT.sub("[redacted identifier]", cleaned)
    return IDENTIFIERS.sub("[redacted identifier]", cleaned)[:limit]


def priority(impact, urgency):
    return MATRIX.get(impact, {}).get(urgency)


def valid_pair(category, subcategory):
    return (category is None and subcategory is None) or subcategory in TAXONOMY.get(category, ())


def retrieval_text(ticket):
    fields = []
    for label, key in (("Title", "title"), ("Description", "description"),
                       ("Symptoms", "symptoms"), ("Application", "application")):
        value = ticket.get(key)
        if isinstance(value, list):
            value = "; ".join(value)
        if value:
            fields.append(f"{label}: {' '.join(redact(str(value)).split())}")
    return "\n".join(fields)


def payload_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=json_value).encode()).hexdigest()


def json_value(value):
    if isinstance(value, (UUID, datetime)):
        return str(value) if isinstance(value, UUID) else value.isoformat()
    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


def utcnow():
    return datetime.now(timezone.utc)


def event(name, **fields):
    logging.getLogger("aura").info(json.dumps({"event": name, **fields}, default=json_value))
