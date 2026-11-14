import contextvars
import logging
import re
import time
import uuid
from typing import Any, Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# Context variable to hold current request ID across async tasks
request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

SENSITIVE_KEY_PATTERN = re.compile(
    r"(?i)(password|token|key|secret|authorization|auth|bearer|credential)"
)


def generate_request_id() -> str:
    """Generate a unique request ID."""
    return f"req_{uuid.uuid4().hex[:12]}"


def mask_sensitive_data(val: Any) -> Any:
    """Recursively mask sensitive values in dictionaries, lists, or strings."""
    if isinstance(val, dict):
        masked = {}
        for k, v in val.items():
            if isinstance(k, str) and SENSITIVE_KEY_PATTERN.search(k):
                masked[k] = "******"
            else:
                masked[k] = mask_sensitive_data(v)
        return masked
    elif isinstance(val, list):
        return [mask_sensitive_data(item) for item in val]
    elif isinstance(val, str):
        # Check if contains common key-value sensitive patterns
        for sensitive_word in ("password", "token", "key", "secret"):
            if sensitive_word in val.lower():
                return re.sub(
                    rf"(?i)({sensitive_word}\s*[:=]\s*)([^\s,;&]+)",
                    r"\1******",
                    val,
                )
        return val
    return val


class SensitiveFilter(logging.Filter):
    """Logging filter that scrubs sensitive environment variables and tokens."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mask_sensitive_data(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = mask_sensitive_data(record.args)
            elif isinstance(record.args, (list, tuple)):
                record.args = tuple(mask_sensitive_data(a) for a in record.args)
        record.request_id = request_id_var.get()
        return True


class RequestIDMiddleware(BaseHTTPMiddleware):
    """FastAPI / Starlette middleware to attach and propagate request IDs."""

    async def dispatch(self, request: Request, call_next: Callable[[Request], Any]) -> Response:
        req_id = request.headers.get("X-Request-ID") or generate_request_id()
        token = request_id_var.set(req_id)
        request.state.request_id = req_id

        logger = logging.getLogger("app.access")
        start_time = time.perf_counter()

        try:
            response: Response = await call_next(request)
            duration_ms = (time.perf_counter() - start_time) * 1000
            response.headers["X-Request-ID"] = req_id
            logger.info(
                f"{request.method} {request.url.path} - {response.status_code} ({duration_ms:.2f}ms)"
            )
            return response
        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                f"{request.method} {request.url.path} - Exception: {type(exc).__name__} ({duration_ms:.2f}ms)"
            )
            raise
        finally:
            request_id_var.reset(token)


def setup_logging(level: int = logging.INFO) -> None:
    """Configure structured logging for the application."""
    log_format = "%(asctime)s [%(levelname)s] [%(request_id)s] %(name)s: %(message)s"
    formatter = logging.Formatter(log_format)

    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    handler.addFilter(SensitiveFilter())

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.handlers = [handler]

    # Suppress verbose loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
