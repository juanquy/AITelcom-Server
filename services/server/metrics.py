from time import time
from typing import Callable

from fastapi import Request, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST


http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    labelnames=("method", "path", "status"),
)

http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    labelnames=("method", "path"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)

webhook_events_total = Counter(
    "webhook_events_total",
    "Total webhook events ingested",
    labelnames=("source",),
)

correlation_incidents_total = Counter(
    "correlation_incidents_total",
    "Total incidents produced by correlation",
)

correlation_duration_seconds = Histogram(
    "correlation_duration_seconds",
    "Correlation processing duration in seconds",
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)


async def metrics_endpoint() -> Response:
    data = generate_latest()
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)


async def prometheus_middleware(request: Request, call_next: Callable):
    start = time()
    path = request.url.path
    method = request.method
    try:
        response = await call_next(request)
        status = str(response.status_code)
        return response
    finally:
        dur = time() - start
        http_request_duration_seconds.labels(method=method, path=path).observe(dur)
        # status may not be defined on exception before response, default 500
        status = locals().get("status", "500")
        http_requests_total.labels(method=method, path=path, status=status).inc()

