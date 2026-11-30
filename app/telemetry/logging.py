import json
import logging

from datetime import datetime, timezone

from opentelemetry import trace
from opentelemetry._logs import get_logger_provider
from opentelemetry.sdk._logs import LoggingHandler

from app.config.settings import Settings


SERVICE_NAME = Settings.COMPONENT_NAME
DEFAULT_EVENT = "log"

COMPONENT_NAME = Settings.COMPONENT_NAME

SEVERITY_MAP = {
    logging.DEBUG: (5, "DEBUG"),
    logging.INFO: (9, "INFO"),
    logging.WARNING: (13, "WARN"),
    logging.ERROR: (17, "ERROR"),
    logging.CRITICAL: (21, "FATAL"),
}


class OTELJsonFormatter(logging.Formatter):
    """
    Formats Python LogRecords into OTEL-compatible JSON.
    """

    def format(self, record: logging.LogRecord) -> str:

        timestamp = datetime.fromtimestamp(record.created, timezone.utc).isoformat()
        observed = datetime.now(timezone.utc).isoformat()

        severity_number, severity_text = SEVERITY_MAP.get(record.levelno, (9, "INFO"))

        event_name = getattr(record, "event", DEFAULT_EVENT)

        attributes = {
            "code.filepath": record.pathname,
            "code.lineno": record.lineno,
            "code.function": record.funcName,
            "logger.name": record.name,
            "event.name": event_name,
            "component.name": COMPONENT_NAME,
        }

        log_entry = {
            "service.name": Settings.OTEL_SERVICE_NAME,
            "component.name": COMPONENT_NAME,
            "event.name": event_name,
            "timestamp": timestamp,
            "observed_timestamp": observed,
            "severity_number": severity_number,
            "severity_text": severity_text,
            "body": record.getMessage(),
            "resource": {
                "service.name": Settings.OTEL_SERVICE_NAME,
                "service.version": Settings.OTEL_SERVICE_VERSION,
            },
            "attributes": attributes,
        }

        #
        # Surface exception details (logger.exception / exc_info=True).
        # Without this the traceback is dropped and only the message shows.
        # json.dumps escapes the newlines, so the line stays single-line.
        #
        if record.exc_info:
            attributes["exception.stacktrace"] = self.formatException(record.exc_info)

        #
        # Include custom attributes passed through logger.info(..., extra={})
        #

        reserved = {
            "name",
            "msg",
            "args",
            "levelname",
            "levelno",
            "pathname",
            "filename",
            "module",
            "exc_info",
            "exc_text",
            "stack_info",
            "lineno",
            "funcName",
            "created",
            "msecs",
            "relativeCreated",
            "thread",
            "threadName",
            "processName",
            "process",
            "message",
            "taskName",
            "event",
            "color_message",
        }

        for key, value in record.__dict__.items():

            if key not in reserved and key not in attributes:

                attributes[key] = value

        #
        # Correlate with the active span, when there is one.
        #
        span_context = trace.get_current_span().get_span_context()

        if span_context.is_valid:

            log_entry["trace_id"] = format(span_context.trace_id, "032x")
            log_entry["span_id"] = format(span_context.span_id, "016x")
            log_entry["trace_flags"] = format(int(span_context.trace_flags), "02x")

        return json.dumps(log_entry, default=str)


logger = logging.getLogger(SERVICE_NAME)

logger.setLevel(logging.INFO)

# The service logger has its own console and OTEL handlers; propagating to the
# root logger as well would print every record twice and export it to OTEL twice.
logger.propagate = False

formatter = OTELJsonFormatter()


#
# Console Handler
#

console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)


#
# OTEL Handler
#

# No formatter: the OTLP record already carries severity, timestamp, trace/span
# ids and resource attributes as fields, so its body is just the message
# (the JSON line is for the console handler above).
otel_handler = LoggingHandler(logger_provider=get_logger_provider())

if not logger.handlers:

    logger.addHandler(console_handler)
    logger.addHandler(otel_handler)


#
# Uvicorn
#
# uvicorn configures its own plain-text handlers ("INFO:     Started server
# process [1]", access lines) before the app is imported, so they bypass the
# JSON formatter. This module is imported while uvicorn loads the app, i.e.
# before its startup/access lines are emitted, so re-point uvicorn's loggers at
# the same single-line JSON console handler. Mirrors uvicorn's own layout:
# "uvicorn" and "uvicorn.access" own a handler and do not propagate;
# "uvicorn.error" has none and propagates to "uvicorn" (no duplicate lines).
#

for _uvicorn_logger_name in ("uvicorn", "uvicorn.access"):

    _uvicorn_logger = logging.getLogger(_uvicorn_logger_name)
    _uvicorn_logger.handlers = [console_handler]
    _uvicorn_logger.propagate = False
    _uvicorn_logger.setLevel(logging.INFO)

logging.getLogger("uvicorn.error").handlers = []


def log_event(level: int, event: str, message: str, **fields) -> None:
    """
    Emit a log line with a stable event name and structured fields.

    Example:
        log_event(logging.INFO, "message_completed", "Message completed",
                  message_id=message.message_id)
    """

    logger.log(level, message, extra={"event": event, **fields})
