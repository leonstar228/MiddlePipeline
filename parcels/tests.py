from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import Parcel, RequestHit


class ParcelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.parcel = Parcel.objects.create(
            tracking_number="ua12345678", origin="Київ", destination="Львів",
            weight_kg="1.5", status=Parcel.Status.TRANSIT,
        )

    def test_home_list_and_filter(self):
        self.assertContains(self.client.get("/"), self.parcel.get_absolute_url())
        self.assertContains(self.client.get("/parcels/"), "UA12345678")
        self.assertNotContains(self.client.get("/parcels/?status=created"), "UA12345678")

    def test_detail_and_search(self):
        for path in ("/parcels/UA12345678/", "/parcels/ua12345678/", "/search/?number=ua12345678"):
            response = self.client.get(path)
            self.assertContains(response, "У дорозі")
            self.assertContains(response, "Львів")
            self.assertEqual(response.context["parcel"], self.parcel)

    def test_valid_lengths_but_unknown_number(self):
        for number in ("0123456789", "ABCDEF0123456789"):
            response = self.client.get("/search/", {"number": number})
            self.assertContains(response, "Посилку не знайдено", status_code=404)

    def test_malformed_search_stops_before_lookup(self):
        invalid = ("", "123456789", "0" * 17, "UA-12345678", "UA12345678 ",
                   "АБ12345678", "UA12345678\n", "UA1234567١")
        with patch("parcels.views.Parcel.objects.get") as lookup:
            for number in invalid:
                with self.subTest(number=number):
                    response = self.client.get("/search/", {"number": number})
                    self.assertContains(response, "Некоректний трек-номер", status_code=400)
            lookup.assert_not_called()

    def test_missing_and_duplicate_parameters(self):
        self.assertEqual(self.client.get("/search/").status_code, 400)
        self.assertEqual(self.client.get("/search/?number=1234567890&number=x").status_code, 400)

    def test_invalid_detail(self):
        for path in ("/parcels/123/", "/parcels/A123456789!/", "/parcels/12345/67890/"):
            self.assertEqual(self.client.get(path).status_code, 400)

    def test_invalid_number_cannot_be_saved(self):
        with self.assertRaises(ValidationError):
            Parcel.objects.create(tracking_number="bad!", origin="Київ", destination="Львів",
                                  weight_kg="1.5")

    def test_lowercase_duplicate_detected_during_model_validation(self):
        duplicate = Parcel(tracking_number="ua12345678", origin="Київ",
                           destination="Львів", weight_kg="1.5")
        with self.assertRaises(ValidationError) as error:
            duplicate.full_clean()
        self.assertEqual(error.exception.error_dict["tracking_number"][0].code, "unique")


class MiddlewareTests(TestCase):
    @override_settings(BLOCKED_IPS={"192.0.2.1"})
    def test_blocked_ip_cannot_override_address(self):
        with self.assertLogs("parcels.requests", level="INFO") as logs:
            response = self.client.get(
                "/search/?number=x", REMOTE_ADDR="192.0.2.1", HTTP_X_FORWARDED_FOR="127.0.0.1",
            )
        self.assertContains(response, "заблоковано", status_code=403)
        self.assertIn("IP заблоковано: 192.0.2.1", logs.output[0])
        self.assertIn("status=403", logs.output[-1])
        self.assertIn("Server-Timing", response)
        self.assertFalse(RequestHit.objects.exists())

    def test_log_and_response_duration(self):
        with self.assertLogs("parcels.requests", level="INFO") as logs:
            response = self.client.get("/search/?number=bad", REMOTE_ADDR="192.0.2.21")
        duration = response["X-Process-Time-Ms"]
        self.assertGreaterEqual(float(duration), 0)
        self.assertEqual(response["Server-Timing"], f"app;dur={duration}")
        self.assertIn(
            f"method=GET url=/search/?number=bad ip=192.0.2.21 time={duration}ms status=400",
            logs.output[-1],
        )

    def test_tenth_request_allowed_eleventh_rejected_and_limit_expires(self):
        start = timezone.now()
        with patch("parcels.middleware.timezone.now", return_value=start) as clock:
            for _ in range(10):
                self.assertEqual(self.client.get("/").status_code, 200)
            response = self.client.get("/parcels/", HTTP_X_FORWARDED_FOR="192.0.2.8")
            self.assertContains(response, "Too Many Requests", status_code=429)
            self.assertEqual(response["Retry-After"], "60")
            self.assertEqual(self.client.get("/", REMOTE_ADDR="192.0.2.8").status_code, 200)
            clock.return_value = start + timedelta(seconds=59)
            self.assertEqual(self.client.get("/")["Retry-After"], "1")
            clock.return_value = start + timedelta(seconds=60)
            self.assertEqual(self.client.get("/").status_code, 200)
            self.assertEqual(RequestHit.objects.count(), 1)

    @override_settings(REQUEST_LIMIT=2)
    def test_window_expires_one_request_at_a_time(self):
        start = timezone.now()
        with patch("parcels.middleware.timezone.now", return_value=start) as clock:
            self.assertEqual(self.client.get("/search/").status_code, 400)
            clock.return_value = start + timedelta(seconds=35)
            self.assertEqual(self.client.get("/").status_code, 200)
            clock.return_value = start + timedelta(seconds=60)
            self.assertEqual(self.client.get("/").status_code, 200)
            self.assertEqual(self.client.get("/")["Retry-After"], "35")
