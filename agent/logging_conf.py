import json
import logging
import sys


class JsonFormatter(logging.Formatter):
    def format(self, record):
        d = {"level": record.levelname, "event": record.getMessage()}
        d.update(getattr(record, "fields", {}))
        return json.dumps(d, default=str)


def get_logger(name: str = "agent") -> logging.Logger:
    log = logging.getLogger(name)
    if not log.handlers:
        h = logging.StreamHandler(sys.stderr)
        h.setFormatter(JsonFormatter())
        log.addHandler(h)
        log.setLevel(logging.INFO)
    return log


def audit(log: logging.Logger, event: str, **fields):
    log.info(event, extra={"fields": fields})
