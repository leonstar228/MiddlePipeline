import re
from decimal import Decimal

from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.urls import reverse

TRACKING_NUMBER = re.compile(r"\A[A-Za-z0-9]{10,16}\Z")
TRACKING_ERROR = "Трек-номер має містити від 10 до 16 латинських літер або цифр без пробілів."


class Parcel(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", "Створено"
        TRANSIT = "transit", "У дорозі"
        ARRIVED = "arrived", "У відділенні"
        DELIVERED = "delivered", "Доставлено"

    tracking_number = models.CharField(
        "трек-номер", unique=True, max_length=16,
        validators=[RegexValidator(TRACKING_NUMBER, TRACKING_ERROR)],
    )
    origin = models.CharField("місто відправлення", max_length=100)
    destination = models.CharField("місто отримання", max_length=100)
    status = models.CharField("статус", max_length=12, choices=Status.choices, default=Status.CREATED)
    weight_kg = models.DecimalField(
        "вага, кг", max_digits=7, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))],
    )
    estimated_delivery = models.DateField("очікувана дата доставки", null=True, blank=True)
    created_at = models.DateTimeField("створено", auto_now_add=True)
    updated_at = models.DateTimeField("оновлено", auto_now=True, db_index=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        verbose_name = "посилка"
        verbose_name_plural = "посилки"

    def clean(self):
        # Normalize before Django checks uniqueness in the admin form.
        if self.tracking_number:
            self.tracking_number = self.tracking_number.upper()

    def save(self, *args, **kwargs):
        field = self._meta.get_field("tracking_number")
        self.tracking_number = field.clean(self.tracking_number, self).upper()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("parcels:detail", args=[self.tracking_number])

    def __str__(self):
        return self.tracking_number


class RequestHit(models.Model):
    """Only admitted requests in the current rate limit window are needed."""

    ip = models.GenericIPAddressField(db_index=True)
    timestamp = models.DateTimeField(db_index=True)
