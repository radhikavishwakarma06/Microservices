
import json
import logging
from datetime import datetime, timezone


class JSONFormatter(logging.Formatter):

    def format(self, record):

        log_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": getattr(record, "service", "processing-service"),
            "event": getattr(record, "event", record.getMessage()),
            "request_id": getattr(record, "request_id", None),
            "correlation_id": getattr(record, "correlation_id", None),
            "job_id": getattr(record, "job_id", None),
            "duration_ms": getattr(record, "duration_ms", None)
        }

        return json.dumps(log_data)


logger = logging.getLogger("processing-service")
logger.setLevel(logging.INFO)

handler = logging.StreamHandler()
handler.setFormatter(JSONFormatter())

logger.addHandler(handler)
logger.propagate = True