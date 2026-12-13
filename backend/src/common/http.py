"""HTTP helpers: JSON responses in the PLAN §6 shape, body parsing, and an
@api decorator that turns ApiError into a clean error response.
CORS headers are added by the HTTP API (CorsConfiguration), not here."""
import base64
import json
import logging
from decimal import Decimal

log = logging.getLogger()
log.setLevel(logging.INFO)

STATUS_FOR_CODE = {
    "VALIDATION_ERROR": 400, "UNAUTHORIZED": 401, "NOT_ISSUER": 403,
    "NOT_FOUND": 404, "ALREADY_REVOKED": 409, "INTERNAL": 500,
}


class ApiError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = STATUS_FOR_CODE.get(code, 400)


def _default(o):
    # DynamoDB returns numbers as Decimal
    if isinstance(o, Decimal):
        return int(o) if o == o.to_integral_value() else float(o)
    raise TypeError(f"not JSON serialisable: {type(o)}")


def ok(body, status=200):
    return {"statusCode": status, "headers": {"content-type": "application/json"},
            "body": json.dumps(body, default=_default)}


def err(code, message, status=None):
    return ok({"error": {"code": code, "message": message}}, status or STATUS_FOR_CODE.get(code, 400))


def parse_body(event):
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        raise ApiError("VALIDATION_ERROR", "body must be valid JSON")
    if not isinstance(data, dict):
        raise ApiError("VALIDATION_ERROR", "body must be a JSON object")
    return data


def path_param(event, name):
    return (event.get("pathParameters") or {}).get(name, "")


def api(routes):
    """Build a Lambda handler that dispatches on routeKey, e.g. "GET /issuer/events"."""
    def handler(event, context=None):
        route = event.get("routeKey", "")
        fn = routes.get(route)
        try:
            if fn is None:
                raise ApiError("NOT_FOUND", f"no route {route}")
            return fn(event)
        except ApiError as e:
            return err(e.code, e.message, e.status)
        except Exception:  # never leak stack traces to the client
            log.exception("unhandled error on %s", route)
            return err("INTERNAL", "internal error")
    return handler
