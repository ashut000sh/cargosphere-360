"""Tests mapped to paper Table 6 (Testing Scenarios and Expected Results)."""
from django.test import TestCase
from rest_framework.test import APIClient

from . import models as m


class CargoSphereTests(TestCase):
    def setUp(self):
        self.c = APIClient()
        mk = lambda n, r: m.User.objects.create_user(n, password="x12345678", role=r)
        self.ops, self.driver, self.other_driver = mk("ops", "operations"), mk("d1", "driver"), mk("d2", "driver")
        self.customs, self.wh_user = mk("cu", "customs"), mk("wh", "warehouse")
        self.wh = m.Warehouse.objects.create(name="KTM")
        self.truck = m.Truck.objects.create(plate_number="T1", capacity_kg=10000)
        self.sup = m.Supplier.objects.create(name="S")
        self.customers = [m.Customer.objects.create(name=f"C{i}") for i in range(10)]
        self.trip = m.Trip.objects.create(truck=self.truck, driver=self.driver, origin="X",
                                          destination_warehouse=self.wh, status="active")

    def booking(self, cust=None):
        b = m.ImportBooking.objects.create(customer=cust or self.customers[0], supplier=self.sup,
                                           origin="Guangzhou", goods_description="g")
        m.CustomsRecord.objects.create(booking=b)
        return b

    def test_create_booking_unique_number(self):
        self.c.force_authenticate(self.ops)
        r = self.c.post("/api/bookings/", {"customer": self.customers[0].pk, "supplier": self.sup.pk,
                                           "origin": "Guangzhou", "goods_description": "phones"})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data["booking_number"].startswith("CS-"))

    def test_register_50_packages_unique(self):
        self.c.force_authenticate(self.ops)
        r = self.c.post("/api/packages/bulk_register/", {"booking": self.booking().pk, "count": 50}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len({p["qr_value"] for p in r.data}), 50)
        self.assertEqual(len({p["package_code"] for p in r.data}), 50)

    def test_consolidate_10_customers_keeps_ownership(self):
        self.c.force_authenticate(self.ops)
        pkgs = [m.Package.objects.create(booking=self.booking(c), weight_kg=10) for c in self.customers]
        r = self.c.post(f"/api/trips/{self.trip.pk}/assign_packages/", {"package_ids": [str(p.pk) for p in pkgs]},
                        format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual({row["customer_name"] for row in r.data}, {c.name for c in self.customers})

    def test_split_booking_and_block_double_active_assignment(self):
        self.c.force_authenticate(self.ops)
        b = self.booking()
        p1, p2 = m.Package.objects.create(booking=b), m.Package.objects.create(booking=b)
        trip2 = m.Trip.objects.create(truck=self.truck, driver=self.driver, origin="X", destination_warehouse=self.wh)
        self.assertEqual(self.c.post(f"/api/trips/{self.trip.pk}/assign_packages/", {"package_ids": [str(p1.pk)]},
                                     format="json").status_code, 200)
        self.assertEqual(self.c.post(f"/api/trips/{trip2.pk}/assign_packages/", {"package_ids": [str(p2.pk)]},
                                     format="json").status_code, 200)
        r = self.c.post(f"/api/trips/{trip2.pk}/assign_packages/", {"package_ids": [str(p1.pk)]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_gps_assigned_vs_unassigned(self):
        pt = {"client_event_id": "e1", "latitude": "27.7", "longitude": "85.3", "recorded_at": "2026-12-01T10:00:00Z"}
        self.c.force_authenticate(self.driver)
        self.assertEqual(self.c.post(f"/api/trips/{self.trip.pk}/gps/", pt, format="json").status_code, 200)
        self.c.force_authenticate(self.other_driver)
        r = self.c.post(f"/api/trips/{self.trip.pk}/gps/", {**pt, "client_event_id": "e2"}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertTrue(m.AuditLog.objects.filter(action="gps_rejected").exists())

    def test_customs_clearance_requires_evidence_and_is_audited(self):
        b = self.booking()
        self.c.force_authenticate(self.customs)
        url = f"/api/customs/{b.customs.pk}/set_status/"
        self.assertEqual(self.c.post(url, {"status": "cleared"}).status_code, 400)
        self.assertEqual(self.c.post(url, {"status": "cleared", "evidence_note": "Agent ref 123"}).status_code, 200)
        self.assertTrue(m.AuditLog.objects.filter(action="customs_status").exists())

    def test_warehouse_reconcile_damaged_and_missing(self):
        b = self.booking()
        p1, p2 = m.Package.objects.create(booking=b), m.Package.objects.create(booking=b)
        for p in (p1, p2):
            m.TripPackage.objects.create(trip=self.trip, package=p)
        self.c.force_authenticate(self.wh_user)
        r = self.c.post("/api/warehouse-movements/receive_scan/",
                        {"trip": self.trip.pk, "value": p1.qr_value, "condition": "damaged"})
        self.assertEqual(r.data["result"], "damaged")
        r = self.c.post("/api/warehouse-movements/close_receiving/", {"trip": self.trip.pk})
        self.assertEqual(r.data["missing"], 1)

    def test_public_tracking_scoped(self):
        b = self.booking()
        tok = m.PublicTrackingToken.objects.create(booking=b)
        r = APIClient().get(f"/api/track/{tok.token}/")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("customer", r.data)
        tok.revoked = True
        tok.save()
        self.assertEqual(APIClient().get(f"/api/track/{tok.token}/").status_code, 404)

    def test_driver_cannot_read_bookings(self):
        self.c.force_authenticate(self.driver)
        self.assertEqual(self.c.get("/api/bookings/").status_code, 403)

    def test_partial_delivery(self):
        b = self.booking()
        p1 = m.Package.objects.create(booking=b, status="received")
        p2 = m.Package.objects.create(booking=b, status="received")
        self.c.force_authenticate(self.ops)
        r = self.c.post("/api/deliveries/", {"customer": b.customer.pk, "address": "KTM",
                                             "package_ids": [str(p1.pk), str(p2.pk)]}, format="json")
        self.assertEqual(r.status_code, 201)
        r = self.c.post(f"/api/deliveries/{r.data['id']}/complete/", {"delivered_ids": [str(p1.pk)]}, format="json")
        self.assertEqual(r.data["status"], "partial")
        p2.refresh_from_db()
        self.assertEqual(p2.status, "ready_to_dispatch")

    def test_no_export_workflow(self):
        self.c.force_authenticate(self.ops)
        self.assertEqual(self.c.get("/api/exports/").status_code, 404)
