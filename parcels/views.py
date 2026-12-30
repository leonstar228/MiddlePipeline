from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.http import require_safe

from .middleware import error_page
from .models import Parcel


@require_safe
def home(request):
    parcels = list(Parcel.objects.all()[:5])
    return render(request, "parcels/home.html", {"parcels": parcels})


@require_safe
def parcel_list(request):
    status = request.GET.get("status")
    parcels = Parcel.objects.all()
    if status in Parcel.Status.values:
        parcels = parcels.filter(status=status)
    else:
        status = ""
    page = Paginator(parcels, 10).get_page(request.GET.get("page"))
    return render(request, "parcels/list.html", {
        "parcels": page, "statuses": Parcel.Status.choices, "status": status,
    })


@require_safe
def parcel_detail(request, tracking_number):
    try:
        parcel = Parcel.objects.get(tracking_number=tracking_number)
    except Parcel.DoesNotExist:
        return error_page(
            request, 404, "Посилку не знайдено",
            "Перевірте трек-номер і повторіть пошук.",
            show_search=True, number=tracking_number,
        )
    steps = [
        (label, i <= Parcel.Status.values.index(parcel.status))
        for i, label in enumerate(Parcel.Status.labels)
    ]
    return render(request, "parcels/detail.html", {"parcel": parcel, "steps": steps})
