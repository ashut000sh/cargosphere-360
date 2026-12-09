from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from . import models as m


@admin.register(m.User)
class CSUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("CargoSphere", {"fields": ("role", "phone")}),)
    list_display = ("username", "first_name", "last_name", "role", "is_active")


for model in [m.Customer, m.Supplier, m.ImportBooking, m.Package, m.Truck, m.Trip, m.TripPackage,
              m.GPSLocation, m.TrackingEvent, m.CustomsRecord, m.CustomsStatusHistory, m.Document,
              m.Warehouse, m.WarehouseMovement, m.Delivery, m.DeliveryPackage, m.PublicTrackingToken]:
    admin.site.register(model)


@admin.register(m.AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "object_type", "object_id")

    def has_change_permission(self, *a):
        return False

    def has_delete_permission(self, *a):
        return False
