"""Load externally provisioned evidence keys without embedding them in reports."""
import base64
import binascii
import os


def load_evidence_key(variable: str = "PATHPROOF_EVIDENCE_KEY") -> bytes:
    """Load a base64-encoded key from the process environment, or fail closed."""
    value = os.environ.get(variable)
    if not value:
        raise ValueError("Evidence key is not configured.")
    try:
        key = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Invalid evidence key encoding.") from None
    if len(key) < 32:
        raise ValueError("Evidence key must contain at least 32 bytes.")
    return key
