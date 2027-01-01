"""Opt-in structured field redaction before evidence capture."""
from .normalization import to_json_safe

DEFAULT_FIELDS = frozenset({"password", "passwd", "api_key", "apikey", "access_token",
                            "refresh_token", "authorization", "secret", "private_key",
                            "client_secret", "cookie", "set_cookie"})


def redact_fields(value, fields):
    value = to_json_safe(value)
    names = {name.casefold().replace("-", "_") for name in fields}
    def visit(item):
        if isinstance(item, dict):
            return {k: "[REDACTED]" if k.casefold().replace("-", "_") in names
                    else visit(v) for k, v in item.items()}
        if isinstance(item, list):
            return [visit(v) for v in item]
        return item
    return visit(value)
