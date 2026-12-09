from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from . import models as m


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = m.User
        fields = ["id", "username", "first_name", "last_name", "email", "phone", "role", "is_active", "password"]

    def create(self, data):
        pw = data.pop("password", None)
        user = m.User(**data)
        user.set_password(pw) if pw else user.set_unusable_password()
        user.save()
        return user

    def update(self, user, data):
        pw = data.pop("password", None)
        for k, v in data.items():
            setattr(user, k, v)
        if pw:
            user.set_password(pw)
        user.save()
        return user


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Customer
        fields = "__all__"


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Supplier
        fields = "__all__"


class PackageSerializer(serializers.ModelSerializer):
    booking_number = serializers.CharField(source="booking.booking_number", read_only=True)
    customer_name = serializers.CharField(source="booking.customer.name", read_only=True)

    class Meta:
        model = m.Package
        fields = "__all__"
        read_only_fields = ["package_code", "qr_value", "status"]


class BookingSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    package_count = serializers.IntegerField(source="packages.count", read_only=True)

    class Meta:
        model = m.ImportBooking
        fields = "__all__"
        read_only_fields = ["booking_number", "created_by"]


class TruckSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Truck
        fields = "__all__"


class TripPackageSerializer(serializers.ModelSerializer):
    package_code = serializers.CharField(source="package.package_code", read_only=True)
    booking_number = serializers.CharField(source="package.booking.booking_number", read_only=True)
    customer_name = serializers.CharField(source="package.booking.customer.name", read_only=True)
    weight_kg = serializers.DecimalField(source="package.weight_kg", max_digits=8, decimal_places=2, read_only=True)

    class Meta:
        model = m.TripPackage
        fields = ["id", "package", "package_code", "booking_number", "customer_name", "weight_kg",
                  "assigned_at", "loaded_at", "unloaded_at"]


class TripSerializer(serializers.ModelSerializer):
    truck_plate = serializers.CharField(source="truck.plate_number", read_only=True)
    driver_name = serializers.CharField(source="driver.get_full_name", read_only=True)
    package_count = serializers.SerializerMethodField()
    last_location = serializers.SerializerMethodField()

    class Meta:
        model = m.Trip
        exclude = ["packages"]
        read_only_fields = ["trip_number"]

    def get_package_count(self, obj):
        return obj.trip_packages.filter(unloaded_at__isnull=True).count()

    def get_last_location(self, obj):
        loc = obj.locations.order_by("-recorded_at").first()
        if not loc:
            return None
        age_min = (timezone.now() - loc.recorded_at).total_seconds() / 60
        return {
            "latitude": float(loc.latitude), "longitude": float(loc.longitude),
            "accuracy_m": loc.accuracy_m, "recorded_at": loc.recorded_at,
            "stale": age_min > settings.GPS_STALE_MINUTES, "age_minutes": round(age_min),
        }

    def validate_driver(self, driver):
        if driver.role != "driver":
            raise serializers.ValidationError("Assigned user must have the driver role.")
        return driver


class GPSLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.GPSLocation
        fields = ["id", "trip", "client_event_id", "latitude", "longitude", "accuracy_m", "recorded_at", "received_at"]
        read_only_fields = ["received_at"]

    def validate(self, data):
        if not (-90 <= data["latitude"] <= 90 and -180 <= data["longitude"] <= 180):
            raise serializers.ValidationError("Invalid coordinates.")
        return data


class TrackingEventSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = m.TrackingEvent
        fields = "__all__"
        read_only_fields = ["recorded_by"]


class CustomsHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = m.CustomsStatusHistory
        fields = "__all__"


class CustomsRecordSerializer(serializers.ModelSerializer):
    booking_number = serializers.CharField(source="booking.booking_number", read_only=True)
    history = CustomsHistorySerializer(many=True, read_only=True)

    class Meta:
        model = m.CustomsRecord
        fields = "__all__"
        read_only_fields = ["status", "cleared_at"]  # changed only via set-status with evidence


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Document
        fields = "__all__"
        read_only_fields = ["uploaded_by"]


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Warehouse
        fields = "__all__"


class WarehouseMovementSerializer(serializers.ModelSerializer):
    package_code = serializers.CharField(source="package.package_code", read_only=True, default=None)

    class Meta:
        model = m.WarehouseMovement
        fields = "__all__"
        read_only_fields = ["recorded_by"]


class DeliveryPackageSerializer(serializers.ModelSerializer):
    package_code = serializers.CharField(source="package.package_code", read_only=True)

    class Meta:
        model = m.DeliveryPackage
        fields = ["id", "package", "package_code", "delivered"]


class DeliverySerializer(serializers.ModelSerializer):
    items = DeliveryPackageSerializer(many=True, read_only=True)
    package_ids = serializers.ListField(child=serializers.UUIDField(), write_only=True, required=False)
    customer_name = serializers.CharField(source="customer.name", read_only=True)

    class Meta:
        model = m.Delivery
        fields = "__all__"
        read_only_fields = ["status", "completed_at", "proof_of_delivery"]


class AuditLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True, default=None)

    class Meta:
        model = m.AuditLog
        fields = "__all__"
