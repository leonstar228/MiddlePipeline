from django.urls import path

from . import views

app_name = "parcels"
urlpatterns = [
    path("", views.home, name="home"),
    path("parcels/", views.parcel_list, name="list"),
    path("parcels/<path:tracking_number>/", views.parcel_detail, name="detail"),
    path("search/", views.parcel_detail, name="search"),
]
