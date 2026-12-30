import logging
from datetime import timedelta
from math import ceil
from time import perf_counter

from django.conf import settings
from django.db import transaction
from django.shortcuts import render
from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin

from .models import TRACKING_ERROR, TRACKING_NUMBER, RequestHit

logger = logging.getLogger("parcels.requests")


def error_page(request, status, title, message, **context):
    return render(request, "parcels/error.html", {
        "status": status, "title": title, "message": message, **context,
    }, status=status)


class RequestLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = perf_counter()
        # Use the direct peer address. Clients can supply arbitrary forwarded headers.
        request.client_ip = request.META.get("REMOTE_ADDR", "0.0.0.0")
        response = self.get_response(request)
        duration = (perf_counter() - start) * 1000
        response["Server-Timing"] = f"app;dur={duration:.2f}"
        response["X-Process-Time-Ms"] = f"{duration:.2f}"
        logger.info(
            "method=%s url=%s ip=%s time=%.2fms status=%d",
            request.method, request.get_full_path(), request.client_ip,
            duration, response.status_code,
        )
        return response


class BlockedIPMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.client_ip in settings.BLOCKED_IPS:
            logger.warning("IP заблоковано: %s", request.client_ip)
            return error_page(request, 403, "Доступ заборонено", "Вашу IP-адресу заблоковано.")
        return self.get_response(request)


@transaction.atomic
def reserve_request(ip):
    now = timezone.now()
    window = timedelta(seconds=settings.REQUEST_WINDOW_SECONDS)
    RequestHit.objects.filter(timestamp__lte=now - window).delete()
    hits = RequestHit.objects.filter(ip=ip).order_by("timestamp")
    if hits.count() >= settings.REQUEST_LIMIT:
        retry = hits.first().timestamp + window - now
        return ceil(retry.total_seconds())
    RequestHit.objects.create(ip=ip, timestamp=now)
    return 0


class RateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        retry_after = reserve_request(request.client_ip)
        if retry_after:
            response = error_page(
                request, 429, "Забагато запитів",
                f"Too Many Requests. Повторіть спробу через {retry_after} с.",
            )
            response["Retry-After"] = str(retry_after)
            return response
        return self.get_response(request)


class TrackingNumberMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        route = request.resolver_match.view_name
        if route == "parcels:search":
            values = request.GET.getlist("number")
            number = values[0] if len(values) == 1 else ""
        elif route == "parcels:detail":
            number = view_kwargs["tracking_number"]
        else:
            return None

        if not TRACKING_NUMBER.fullmatch(number):
            return error_page(request, 400, "Некоректний трек-номер", TRACKING_ERROR,
                              show_search=True, number=number)
        view_kwargs["tracking_number"] = number.upper()
        return None
