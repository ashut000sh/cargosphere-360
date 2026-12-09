"""Synthetic demo data (no real customer data). Usage: python manage.py seed_demo"""
from django.core.management.base import BaseCommand

from core import models as m

USERS = [("admin", "admin"), ("ops", "operations"), ("origin", "origin"), ("customs", "customs"),
         ("driver1", "driver"), ("warehouse", "warehouse"), ("delivery", "delivery")]


class Command(BaseCommand):
    help = "Create synthetic demo users and import data"

    def handle(self, *args, **opts):
        for username, role in USERS:
            u, created = m.User.objects.get_or_create(username=username, defaults={"role": role,
                                                                                    "first_name": username.title()})
            if created:
                u.set_password("demo12345")
                u.is_staff = u.is_superuser = role == "admin"
                u.save()
        wh, _ = m.Warehouse.objects.get_or_create(name="Kathmandu Main Warehouse")
        truck, _ = m.Truck.objects.get_or_create(plate_number="BA 2 KHA 1234", defaults={"capacity_kg": 8000})
        sup, _ = m.Supplier.objects.get_or_create(name="Yiwu Trading Co.", defaults={"city": "Yiwu"})
        customers = [m.Customer.objects.get_or_create(name=n)[0]
                     for n in ["Himal Electronics", "Everest Garments", "Lumbini Home Store"]]
        if not m.ImportBooking.objects.exists():
            for c in customers:
                b = m.ImportBooking.objects.create(customer=c, supplier=sup, origin="Guangzhou, China",
                                                   goods_description="Mixed consumer goods", expected_packages=5)
                m.CustomsRecord.objects.create(booking=b, border_point="Rasuwagadhi")
                for i in range(5):
                    m.Package.objects.create(booking=b, weight_kg=20 + i, description=f"Carton {i + 1}")
            m.Trip.objects.create(truck=truck, driver=m.User.objects.get(username="driver1"),
                                  origin="Kerung, China", destination_warehouse=wh)
        self.stdout.write(self.style.SUCCESS("Demo data ready. All demo passwords: demo12345"))
