from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from parcels.models import Parcel


class Command(BaseCommand):
    help = "Додати демонстраційні посилки без зміни наявних записів"

    def handle(self, *args, **options):
        now = timezone.now()
        data = [
            ("UA2048157392", "Київ", "Львів", "transit", "2.4", 12),
            ("UA7319624085", "Одеса", "Дніпро", "delivered", "0.8", 58),
            ("UA5092831647", "Харків", "Київ", "arrived", "1.7", 152),
            ("UA8426103957", "Львів", "Тернопіль", "created", "4.5", 270),
            ("UA1637582049", "Вінниця", "Одеса", "transit", "3.2", 605),
            ("UA9243658170", "Полтава", "Черкаси", "delivered", "0.5", 1440),
            ("UA4209618537", "Суми", "Київ", "delivered", "6", 1660),
            ("UA3518476290", "Дніпро", "Луцьк", "arrived", "1", 1820),
        ]
        count = 0
        for number, origin, destination, status, weight, minutes in data:
            updated = now - timedelta(minutes=minutes)
            created = updated if status == "created" else updated - timedelta(days=1)
            delivery = timezone.localdate(updated)
            if status in ("created", "transit"):
                delivery += timedelta(days=1)
            parcel, added = Parcel.objects.get_or_create(
                tracking_number=number,
                defaults=dict(origin=origin, destination=destination, status=status,
                              weight_kg=weight, estimated_delivery=delivery),
            )
            if added:
                Parcel.objects.filter(pk=parcel.pk).update(created_at=created, updated_at=updated)
                count += 1
        self.stdout.write(f"Додано посилок: {count}")
