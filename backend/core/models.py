"""CargoSphere 360 data model (paper Table 5). Import-only: there is no export workflow."""
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class TimeStamped(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


# ---------- Users and roles ----------
class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrator"
        OPERATIONS = "operations", "Operations"
        ORIGIN = "origin", "Import / origin staff"
        CUSTOMS = "customs", "Customs / documentation"
        DRIVER = "driver", "Driver"
        WAREHOUSE = "warehouse", "Warehouse"
        DELIVERY = "delivery", "Delivery"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.OPERATIONS)
    phone = models.CharField(max_length=30, blank=True)


# ---------- Customers and suppliers ----------
class Customer(TimeStamped):
    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Supplier(TimeStamped):
    name = models.CharField(max_length=200)
    country = models.CharField(max_length=80, default="China")
    city = models.CharField(max_length=80, blank=True)
    contact = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"{self.name} ({self.country})"


# ---------- Import bookings ----------
class ImportBooking(TimeStamped):
    class Status(models.TextChoices):
        BOOKED = "booked", "Booked"
        AT_ORIGIN = "at_origin", "Collected at origin"
        IN_TRANSIT = "in_transit", "In transit"
        AT_BORDER = "at_border", "At border / customs"
        CLEARED = "cleared", "Customs cleared"
        IN_WAREHOUSE = "in_warehouse", "Received in Nepal warehouse"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
        READY_TO_COLLECT = "ready_to_collect", "Ready to collect"
        DELIVERED = "delivered", "Delivered"

    booking_number = models.CharField(max_length=20, unique=True, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="bookings")
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="bookings")
    origin = models.CharField(max_length=150)
    nepal_destination = models.CharField(max_length=150, default="Kathmandu")
    goods_description = models.TextField()
    expected_packages = models.PositiveIntegerField(default=1)
    total_weight_kg = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_volume_cbm = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    shipping_reference = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.BOOKED)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.booking_number:
            self.booking_number = "CS-" + timezone.now().strftime("%y%m") + "-" + secrets.token_hex(3).upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.booking_number


# ---------- Packages and QR ----------
class Package(TimeStamped):
    class Condition(models.TextChoices):
        GOOD = "good", "Good"
        DAMAGED = "damaged", "Damaged"
        MISSING = "missing", "Missing"

    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        LOADED = "loaded", "Loaded on trip"
        RECEIVED = "received", "Received at warehouse"
        READY_TO_DISPATCH = "ready_to_dispatch", "Ready to dispatch"
        READY_TO_COLLECT = "ready_to_collect", "Ready to collect"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
        DELIVERED = "delivered", "Delivered"

    booking = models.ForeignKey(ImportBooking, on_delete=models.PROTECT, related_name="packages")
    package_code = models.CharField(max_length=30, unique=True, editable=False)
    qr_value = models.CharField(max_length=64, unique=True, editable=False)
    description = models.CharField(max_length=200, blank=True)
    length_cm = models.DecimalField(max_digits=8, decimal_places=1, default=0)
    width_cm = models.DecimalField(max_digits=8, decimal_places=1, default=0)
    height_cm = models.DecimalField(max_digits=8, decimal_places=1, default=0)
    weight_kg = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    condition = models.CharField(max_length=20, choices=Condition.choices, default=Condition.GOOD)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.REGISTERED)
    storage_location = models.CharField(max_length=60, blank=True)

    def save(self, *args, **kwargs):
        if not self.package_code:
            self.package_code = f"PKG-{secrets.token_hex(4).upper()}"
        if not self.qr_value:
            self.qr_value = secrets.token_urlsafe(24)
        super().save(*args, **kwargs)

    @property
    def customer(self):
        return self.booking.customer

    def __str__(self):
        return self.package_code


# ---------- Trips and consolidation ----------
class Truck(TimeStamped):
    plate_number = models.CharField(max_length=30, unique=True)
    capacity_kg = models.DecimalField(max_digits=10, decimal_places=2)
    capacity_cbm = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.plate_number


class Trip(TimeStamped):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        ACTIVE = "active", "Active"
        AT_BORDER = "at_border", "At border"
        ARRIVED = "arrived", "Arrived in Nepal warehouse"
        CLOSED = "closed", "Closed"

    ACTIVE_STATES = [Status.PLANNED, Status.ACTIVE, Status.AT_BORDER]

    trip_number = models.CharField(max_length=20, unique=True, editable=False)
    truck = models.ForeignKey(Truck, on_delete=models.PROTECT, related_name="trips")
    driver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="trips",
                               limit_choices_to={"role": "driver"})
    origin = models.CharField(max_length=150)
    border_point = models.CharField(max_length=100, default="Rasuwagadhi / Kerung")
    destination_warehouse = models.ForeignKey("Warehouse", on_delete=models.PROTECT, related_name="incoming_trips")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    departed_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    packages = models.ManyToManyField(Package, through="TripPackage", related_name="trips")

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.trip_number:
            self.trip_number = "TR-" + timezone.now().strftime("%y%m%d") + "-" + secrets.token_hex(2).upper()
        super().save(*args, **kwargs)

    @property
    def is_active(self):
        return self.status in self.ACTIVE_STATES

    def load_kg(self):
        return sum((tp.package.weight_kg for tp in self.trip_packages.filter(unloaded_at__isnull=True)
                    .select_related("package")), 0)

    def __str__(self):
        return self.trip_number


class TripPackage(models.Model):
    """Junction linking packages to trips over time (a booking may be split across trips)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="trip_packages")
    package = models.ForeignKey(Package, on_delete=models.PROTECT, related_name="trip_links")
    assigned_at = models.DateTimeField(auto_now_add=True)
    loaded_at = models.DateTimeField(null=True, blank=True)
    unloaded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("trip", "package")

    def clean(self):
        clash = TripPackage.objects.filter(package=self.package, trip__status__in=Trip.ACTIVE_STATES,
                                           unloaded_at__isnull=True).exclude(pk=self.pk)
        if clash.exists():
            raise ValidationError("Package is already assigned to another active trip.")


# ---------- GPS and checkpoints ----------
class GPSLocation(models.Model):
    id = models.BigAutoField(primary_key=True)
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="locations")
    driver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    client_event_id = models.CharField(max_length=64, unique=True)  # de-duplicates offline queue uploads
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    accuracy_m = models.FloatField(null=True, blank=True)
    recorded_at = models.DateTimeField()  # device time
    received_at = models.DateTimeField(auto_now_add=True)  # server time

    class Meta:
        ordering = ["-recorded_at"]


class TrackingEvent(TimeStamped):
    """Verified operational event (QR scan / checkpoint). Not inferred from GPS."""
    class Kind(models.TextChoices):
        REGISTERED = "registered", "Package registered"
        COLLECTED = "collected", "Collected at origin"
        LOADED = "loaded", "Loaded on truck"
        DEPARTED = "departed", "Trip departed"
        BORDER_ARRIVED = "border_arrived", "Arrived at border"
        CUSTOMS_CLEARED = "customs_cleared", "Customs cleared"
        WAREHOUSE_RECEIVED = "warehouse_received", "Received in Nepal warehouse"
        EXCEPTION = "exception", "Exception"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
        DELIVERED = "delivered", "Delivered"

    kind = models.CharField(max_length=30, choices=Kind.choices)
    booking = models.ForeignKey(ImportBooking, on_delete=models.CASCADE, related_name="events")
    package = models.ForeignKey(Package, null=True, blank=True, on_delete=models.CASCADE, related_name="events")
    trip = models.ForeignKey(Trip, null=True, blank=True, on_delete=models.SET_NULL, related_name="events")
    location_name = models.CharField(max_length=150, blank=True)
    note = models.TextField(blank=True)
    customer_visible = models.BooleanField(default=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-created_at"]


# ---------- Customs and documents ----------
class CustomsRecord(TimeStamped):
    class Status(models.TextChoices):
        PENDING = "pending", "Documents pending"
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under review"
        QUERY = "query", "Query raised"
        CHARGES_PENDING = "charges_pending", "Charges pending"
        CLEARED = "cleared", "Cleared"
        ON_HOLD = "on_hold", "On hold"

    booking = models.OneToOneField(ImportBooking, on_delete=models.CASCADE, related_name="customs")
    customs_reference = models.CharField(max_length=100, blank=True)
    border_point = models.CharField(max_length=100, blank=True)
    customs_agent = models.CharField(max_length=150, blank=True, help_text="Licensed agent remains responsible.")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    query_notes = models.TextField(blank=True)
    cleared_at = models.DateTimeField(null=True, blank=True)


class CustomsStatusHistory(models.Model):
    id = models.BigAutoField(primary_key=True)
    record = models.ForeignKey(CustomsRecord, on_delete=models.CASCADE, related_name="history")
    old_status = models.CharField(max_length=20)
    new_status = models.CharField(max_length=20)
    evidence_note = models.TextField()
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    changed_at = models.DateTimeField(auto_now_add=True)


def validate_upload(f):
    if f.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise ValidationError(f"File larger than {settings.MAX_UPLOAD_MB} MB.")
    ext = f.name.rsplit(".", 1)[-1].lower()
    if ext not in {"pdf", "jpg", "jpeg", "png"}:
        raise ValidationError("Only PDF, JPG and PNG files are allowed.")


class Document(TimeStamped):
    class Kind(models.TextChoices):
        INVOICE = "invoice", "Commercial invoice"
        PACKING_LIST = "packing_list", "Packing list"
        BILL = "bill", "Bill of lading / CMR"
        CUSTOMS = "customs", "Customs evidence"
        INSPECTION = "inspection", "Inspection photo"
        POD = "pod", "Proof of delivery"
        OTHER = "other", "Other"

    booking = models.ForeignKey(ImportBooking, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    file = models.FileField(upload_to="documents/%Y/%m/", validators=[validate_upload])
    received = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)


# ---------- Warehouse ----------
class Warehouse(TimeStamped):
    name = models.CharField(max_length=100)
    city = models.CharField(max_length=80, default="Kathmandu")

    def __str__(self):
        return self.name


class WarehouseMovement(TimeStamped):
    class Result(models.TextChoices):
        RECEIVED = "received", "Received"
        MISSING = "missing", "Missing"
        EXTRA = "extra", "Extra (not on manifest)"
        DAMAGED = "damaged", "Damaged"
        MOVED = "moved", "Moved storage location"

    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="movements")
    trip = models.ForeignKey(Trip, null=True, blank=True, on_delete=models.SET_NULL)
    package = models.ForeignKey(Package, null=True, blank=True, on_delete=models.PROTECT, related_name="movements")
    scanned_value = models.CharField(max_length=64, blank=True)
    result = models.CharField(max_length=20, choices=Result.choices)
    storage_location = models.CharField(max_length=60, blank=True)
    note = models.TextField(blank=True)
    resolved = models.BooleanField(default=False)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)


# ---------- Delivery ----------
class Delivery(TimeStamped):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        OUT = "out", "Out for delivery"
        COMPLETED = "completed", "Completed"
        PARTIAL = "partial", "Partially delivered"
        FAILED = "failed", "Failed"

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="deliveries")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    address = models.TextField()
    recipient_name = models.CharField(max_length=150, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    proof_of_delivery = models.FileField(upload_to="pod/%Y/%m/", null=True, blank=True, validators=[validate_upload])
    completed_at = models.DateTimeField(null=True, blank=True)


class DeliveryPackage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="items")
    package = models.ForeignKey(Package, on_delete=models.PROTECT, related_name="delivery_items")
    delivered = models.BooleanField(default=False)


# ---------- Public tracking and audit ----------
def _token():
    return secrets.token_urlsafe(32)


def _expiry():
    return timezone.now() + timedelta(days=settings.TRACKING_TOKEN_DAYS)


class PublicTrackingToken(TimeStamped):
    booking = models.ForeignKey(ImportBooking, on_delete=models.CASCADE, related_name="tracking_tokens")
    token = models.CharField(max_length=64, unique=True, default=_token, editable=False)
    expires_at = models.DateTimeField(default=_expiry)
    revoked = models.BooleanField(default=False)

    def is_valid(self):
        return not self.revoked and self.expires_at > timezone.now()


class AuditLog(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=60)
    object_type = models.CharField(max_length=60)
    object_id = models.CharField(max_length=64)
    detail = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


def audit(user, action, obj, **detail):
    AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action, object_type=type(obj).__name__, object_id=str(obj.pk), detail=detail,
    )
