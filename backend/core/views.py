import io

import qrcode
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from . import models as m
from . import serializers as s
from .permissions import role_permission


class AuditedViewSet(viewsets.ModelViewSet):
    """Logs create/update. Deletion is disabled: corrections go through updates, never silent deletes."""
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def perform_create(self, serializer):
        obj = serializer.save()
        m.audit(self.request.user, "create", obj)

    def perform_update(self, serializer):
        obj = serializer.save()
        m.audit(self.request.user, "update", obj, fields=list(serializer.validated_data.keys()))


class UserViewSet(AuditedViewSet):
    queryset = m.User.objects.all().order_by("username")
    serializer_class = s.UserSerializer
    permission_classes = [role_permission("admin")]

    @action(detail=False, permission_classes=[IsAuthenticated])
    def me(self, request):
        return Response(s.UserSerializer(request.user).data)


class CustomerViewSet(AuditedViewSet):
    queryset = m.Customer.objects.all().order_by("name")
    serializer_class = s.CustomerSerializer
    permission_classes = [role_permission("origin", read_roles=("customs", "warehouse", "delivery"))]


class SupplierViewSet(AuditedViewSet):
    queryset = m.Supplier.objects.all().order_by("name")
    serializer_class = s.SupplierSerializer
    permission_classes = [role_permission("origin", read_roles=("customs",))]


class BookingViewSet(AuditedViewSet):
    serializer_class = s.BookingSerializer
    permission_classes = [role_permission("origin", read_roles=("customs", "warehouse", "delivery"))]

    def get_queryset(self):
        qs = m.ImportBooking.objects.select_related("customer", "supplier")
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(Q(booking_number__icontains=q) | Q(customer__name__icontains=q)
                           | Q(packages__package_code__icontains=q)).distinct()
        if st := self.request.query_params.get("status"):
            qs = qs.filter(status=st)
        return qs

    def perform_create(self, serializer):
        booking = serializer.save(created_by=self.request.user)
        m.CustomsRecord.objects.create(booking=booking)
        m.audit(self.request.user, "create", booking)

    @action(detail=True, methods=["post"])
    def tracking_link(self, request, pk=None):
        booking = self.get_object()
        tok = m.PublicTrackingToken.objects.create(booking=booking)
        m.audit(request.user, "tracking_link_created", booking)
        return Response({"token": tok.token, "expires_at": tok.expires_at})

    @action(detail=True, methods=["post"])
    def revoke_links(self, request, pk=None):
        booking = self.get_object()
        n = booking.tracking_tokens.filter(revoked=False).update(revoked=True)
        m.audit(request.user, "tracking_links_revoked", booking, count=n)
        return Response({"revoked": n})

    @action(detail=True)
    def timeline(self, request, pk=None):
        return Response(s.TrackingEventSerializer(self.get_object().events.all(), many=True).data)


class PackageViewSet(AuditedViewSet):
    serializer_class = s.PackageSerializer
    permission_classes = [role_permission("origin", "warehouse", read_roles=("customs", "delivery", "driver"))]

    def get_queryset(self):
        qs = m.Package.objects.select_related("booking__customer")
        if b := self.request.query_params.get("booking"):
            qs = qs.filter(booking_id=b)
        if st := self.request.query_params.get("status"):
            qs = qs.filter(status=st)
        return qs.order_by("package_code")

    def perform_create(self, serializer):
        pkg = serializer.save()
        m.TrackingEvent.objects.create(kind="registered", booking=pkg.booking, package=pkg,
                                       recorded_by=self.request.user, customer_visible=False)
        m.audit(self.request.user, "create", pkg)

    @action(detail=False, methods=["post"])
    def bulk_register(self, request):
        """Register N packages for a booking in one transaction."""
        booking = get_object_or_404(m.ImportBooking, pk=request.data.get("booking"))
        count = int(request.data.get("count", 1))
        if not 1 <= count <= 500:
            raise ValidationError("count must be 1-500")
        with transaction.atomic():
            pkgs = []
            for _ in range(count):
                p = m.Package.objects.create(booking=booking, weight_kg=request.data.get("weight_kg", 0),
                                             description=request.data.get("description", ""))
                pkgs.append(p)
            m.audit(request.user, "bulk_register", booking, count=count)
        return Response(s.PackageSerializer(pkgs, many=True).data, status=status.HTTP_201_CREATED)

    @action(detail=True)
    def qr(self, request, pk=None):
        pkg = self.get_object()
        img = qrcode.make(pkg.qr_value)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return HttpResponse(buf.getvalue(), content_type="image/png")

    @action(detail=False)
    def scan(self, request):
        value = request.query_params.get("value", "")
        pkg = m.Package.objects.filter(Q(qr_value=value) | Q(package_code=value)).select_related("booking__customer").first()
        if not pkg:
            return Response({"detail": "Unknown package"}, status=404)
        data = s.PackageSerializer(pkg).data
        data["history"] = s.TrackingEventSerializer(pkg.events.all(), many=True).data
        return Response(data)


class TruckViewSet(AuditedViewSet):
    queryset = m.Truck.objects.all()
    serializer_class = s.TruckSerializer
    permission_classes = [role_permission()]


class TripViewSet(AuditedViewSet):
    serializer_class = s.TripSerializer
    permission_classes = [role_permission(read_roles=("driver", "warehouse", "customs"))]

    def get_queryset(self):
        qs = m.Trip.objects.select_related("truck", "driver", "destination_warehouse")
        if self.request.user.role == "driver":
            qs = qs.filter(driver=self.request.user)  # drivers see only their own trips
        return qs

    @action(detail=True)
    def manifest(self, request, pk=None):
        trip = self.get_object()
        items = trip.trip_packages.select_related("package__booking__customer").order_by(
            "package__booking__customer__name")
        return Response(s.TripPackageSerializer(items, many=True).data)

    @action(detail=True, methods=["post"])
    def assign_packages(self, request, pk=None):
        trip = self.get_object()
        if not trip.is_active:
            raise ValidationError("Trip is not open for assignment.")
        ids = request.data.get("package_ids", [])
        with transaction.atomic():
            pkgs = list(m.Package.objects.select_for_update().filter(pk__in=ids))
            if len(pkgs) != len(set(ids)):
                raise ValidationError("Some packages were not found.")
            new_weight = trip.load_kg() + sum(p.weight_kg for p in pkgs)
            if new_weight > trip.truck.capacity_kg:
                raise ValidationError(f"Truck capacity exceeded ({new_weight} kg > {trip.truck.capacity_kg} kg).")
            for p in pkgs:
                tp = m.TripPackage(trip=trip, package=p)
                try:
                    tp.clean()
                except DjangoValidationError:
                    raise ValidationError(f"{p.package_code} is already on another active trip.")
                tp.save()
            m.audit(request.user, "assign_packages", trip, packages=[str(p.pk) for p in pkgs])
        return Response(s.TripPackageSerializer(trip.trip_packages.all(), many=True).data)

    @action(detail=True, methods=["post"], permission_classes=[role_permission("driver", "origin")])
    def load_scan(self, request, pk=None):
        trip = self.get_object()
        tp = trip.trip_packages.filter(package__qr_value=request.data.get("value")).select_related("package").first()
        if not tp:
            raise ValidationError("Package is not on this trip's manifest.")
        with transaction.atomic():
            tp.loaded_at = timezone.now()
            tp.save()
            tp.package.status = "loaded"
            tp.package.save()
            m.TrackingEvent.objects.create(kind="loaded", booking=tp.package.booking, package=tp.package,
                                           trip=trip, recorded_by=request.user)
        return Response({"ok": True, "package_code": tp.package.package_code})

    @action(detail=True, methods=["post"], permission_classes=[role_permission("driver")])
    def checkpoint(self, request, pk=None):
        """Verified trip-level checkpoint: departed, border_arrived, customs_cleared."""
        trip = self.get_object()
        kind = request.data.get("kind")
        if kind not in {"departed", "border_arrived", "customs_cleared"}:
            raise ValidationError("Invalid checkpoint.")
        if request.user.role == "driver" and kind == "customs_cleared":
            raise PermissionDenied("Only customs staff can record clearance.")
        with transaction.atomic():
            trip.status = {"departed": "active", "border_arrived": "at_border", "customs_cleared": "at_border"}[kind]
            if kind == "departed":
                trip.departed_at = timezone.now()
            trip.save()
            booking_status = {"departed": "in_transit", "border_arrived": "at_border", "customs_cleared": None}[kind]
            for b in m.ImportBooking.objects.filter(packages__trip_links__trip=trip).distinct():
                m.TrackingEvent.objects.create(kind=kind, booking=b, trip=trip, recorded_by=request.user,
                                               location_name=request.data.get("location_name", trip.border_point))
                if booking_status:
                    b.status = booking_status
                    b.save()
            m.audit(request.user, f"checkpoint_{kind}", trip)
        return Response(s.TripSerializer(trip).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def gps(self, request, pk=None):
        """Accepts one point or a list (offline queue). Only the assigned driver, only during an active trip."""
        trip = get_object_or_404(m.Trip, pk=pk)
        if request.user != trip.driver:
            m.audit(request.user, "gps_rejected", trip, reason="not assigned driver")
            raise PermissionDenied("Only the assigned driver can submit GPS for this trip.")
        if not trip.is_active:
            raise ValidationError("GPS is only accepted during an active trip.")
        points = request.data if isinstance(request.data, list) else [request.data]
        saved = 0
        for pt in points:
            pt = {**pt, "trip": trip.pk}
            if m.GPSLocation.objects.filter(client_event_id=pt.get("client_event_id")).exists():
                continue  # duplicate from offline retry
            ser = s.GPSLocationSerializer(data=pt)
            ser.is_valid(raise_exception=True)
            ser.save(driver=request.user)
            saved += 1
        return Response({"saved": saved})

    @action(detail=True)
    def locations(self, request, pk=None):
        trip = self.get_object()
        return Response(s.GPSLocationSerializer(trip.locations.all()[:200], many=True).data)


class CustomsViewSet(AuditedViewSet):
    serializer_class = s.CustomsRecordSerializer
    permission_classes = [role_permission("customs")]
    queryset = m.CustomsRecord.objects.select_related("booking").prefetch_related("history")

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        rec = self.get_object()
        new = request.data.get("status")
        evidence = (request.data.get("evidence_note") or "").strip()
        if new not in m.CustomsRecord.Status.values:
            raise ValidationError("Invalid status.")
        if not evidence:
            raise ValidationError("Evidence note is required for every customs status change.")
        with transaction.atomic():
            m.CustomsStatusHistory.objects.create(record=rec, old_status=rec.status, new_status=new,
                                                  evidence_note=evidence, changed_by=request.user)
            rec.status = new
            if new == "cleared":
                rec.cleared_at = timezone.now()
                rec.booking.status = "cleared"
                rec.booking.save()
                m.TrackingEvent.objects.create(kind="customs_cleared", booking=rec.booking,
                                               recorded_by=request.user, location_name=rec.border_point)
            rec.save()
            m.audit(request.user, "customs_status", rec, new=new)
        return Response(s.CustomsRecordSerializer(rec).data)


class DocumentViewSet(AuditedViewSet):
    serializer_class = s.DocumentSerializer
    permission_classes = [role_permission("customs", "origin")]

    def get_queryset(self):
        qs = m.Document.objects.all()
        if b := self.request.query_params.get("booking"):
            qs = qs.filter(booking_id=b)
        return qs

    def perform_create(self, serializer):
        doc = serializer.save(uploaded_by=self.request.user)
        m.audit(self.request.user, "upload", doc, kind=doc.kind)


class WarehouseViewSet(AuditedViewSet):
    queryset = m.Warehouse.objects.all()
    serializer_class = s.WarehouseSerializer
    permission_classes = [role_permission(read_roles=("warehouse", "delivery"))]


class WarehouseMovementViewSet(AuditedViewSet):
    serializer_class = s.WarehouseMovementSerializer
    permission_classes = [role_permission("warehouse")]

    def get_queryset(self):
        qs = m.WarehouseMovement.objects.select_related("package")
        if self.request.query_params.get("exceptions") == "1":
            qs = qs.filter(result__in=["missing", "extra", "damaged"], resolved=False)
        return qs.order_by("-created_at")

    @action(detail=False, methods=["post"])
    def receive_scan(self, request):
        """Scan a package arriving on a trip; flags extras automatically."""
        trip = get_object_or_404(m.Trip, pk=request.data.get("trip"))
        value = request.data.get("value", "")
        condition = request.data.get("condition", "good")
        location = request.data.get("storage_location", "")
        tp = trip.trip_packages.filter(package__qr_value=value).select_related("package__booking").first()
        with transaction.atomic():
            if not tp:
                mv = m.WarehouseMovement.objects.create(warehouse=trip.destination_warehouse, trip=trip,
                                                        scanned_value=value, result="extra",
                                                        package=m.Package.objects.filter(qr_value=value).first(),
                                                        recorded_by=request.user, note="Not on manifest")
                return Response(s.WarehouseMovementSerializer(mv).data, status=status.HTTP_201_CREATED)
            pkg = tp.package
            tp.unloaded_at = timezone.now()
            tp.save()
            result = "damaged" if condition == "damaged" else "received"
            pkg.condition = condition
            pkg.status = "received"
            pkg.storage_location = location
            pkg.save()
            mv = m.WarehouseMovement.objects.create(warehouse=trip.destination_warehouse, trip=trip, package=pkg,
                                                    scanned_value=value, result=result, storage_location=location,
                                                    note=request.data.get("note", ""), recorded_by=request.user)
            m.TrackingEvent.objects.create(kind="warehouse_received", booking=pkg.booking, package=pkg, trip=trip,
                                           location_name=trip.destination_warehouse.name, recorded_by=request.user)
            if result == "damaged":
                m.TrackingEvent.objects.create(kind="exception", booking=pkg.booking, package=pkg,
                                               note="Damaged on receipt", customer_visible=False,
                                               recorded_by=request.user)
            if not pkg.booking.packages.exclude(status__in=["received", "ready_to_dispatch", "ready_to_collect",
                                                             "out_for_delivery", "delivered"]).exists():
                pkg.booking.status = "in_warehouse"
                pkg.booking.save()
        return Response(s.WarehouseMovementSerializer(mv).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def close_receiving(self, request):
        """Mark every manifest package not scanned as missing, then close the trip."""
        trip = get_object_or_404(m.Trip, pk=request.data.get("trip"))
        with transaction.atomic():
            missing = trip.trip_packages.filter(unloaded_at__isnull=True).select_related("package")
            out = []
            for tp in missing:
                out.append(m.WarehouseMovement.objects.create(
                    warehouse=trip.destination_warehouse, trip=trip, package=tp.package, result="missing",
                    recorded_by=request.user, note="Expected on manifest, not scanned"))
                m.TrackingEvent.objects.create(kind="exception", booking=tp.package.booking, package=tp.package,
                                               note="Missing at receiving", customer_visible=False,
                                               recorded_by=request.user)
            trip.status = "arrived"
            trip.arrived_at = timezone.now()
            trip.save()
            m.audit(request.user, "close_receiving", trip, missing=len(out))
        return Response({"missing": len(out), "trip_status": trip.status})


class DeliveryViewSet(AuditedViewSet):
    serializer_class = s.DeliverySerializer
    permission_classes = [role_permission("delivery", "warehouse")]

    def get_queryset(self):
        qs = m.Delivery.objects.select_related("customer").prefetch_related("items__package")
        if self.request.user.role == "delivery":
            qs = qs.filter(assigned_to=self.request.user)
        return qs.order_by("-created_at")

    def perform_create(self, serializer):
        ids = serializer.validated_data.pop("package_ids", [])
        with transaction.atomic():
            d = serializer.save()
            pkgs = m.Package.objects.filter(pk__in=ids, booking__customer=d.customer, status__in=[
                "received", "ready_to_dispatch"])
            if pkgs.count() != len(ids):
                raise ValidationError("Packages must belong to this customer and be in the warehouse.")
            for p in pkgs:
                m.DeliveryPackage.objects.create(delivery=d, package=p)
                p.status = "out_for_delivery"
                p.save()
                m.TrackingEvent.objects.create(kind="out_for_delivery", booking=p.booking, package=p,
                                               recorded_by=self.request.user)
            m.audit(self.request.user, "create", d, packages=len(ids))

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Body: delivered_ids (list), recipient_name, optional proof_of_delivery file."""
        d = self.get_object()
        delivered_ids = set(map(str, request.data.getlist("delivered_ids") if hasattr(request.data, "getlist")
                                else request.data.get("delivered_ids", [])))
        with transaction.atomic():
            for item in d.items.select_related("package__booking"):
                p = item.package
                if str(p.pk) in delivered_ids:
                    item.delivered = True
                    p.status = "delivered"
                    m.TrackingEvent.objects.create(kind="delivered", booking=p.booking, package=p,
                                                   recorded_by=request.user)
                else:
                    p.status = "ready_to_dispatch"  # remains pending
                item.save()
                p.save()
                b = p.booking
                if not b.packages.exclude(status="delivered").exists():
                    b.status = "delivered"
                    b.save()
            d.recipient_name = request.data.get("recipient_name", d.recipient_name)
            if f := request.FILES.get("proof_of_delivery"):
                m.validate_upload(f)
                d.proof_of_delivery = f
            total = d.items.count()
            done = d.items.filter(delivered=True).count()
            d.status = "completed" if done == total else ("partial" if done else "failed")
            d.completed_at = timezone.now()
            d.save()
            m.audit(request.user, "delivery_complete", d, delivered=done, total=total)
        return Response(s.DeliverySerializer(d).data)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = m.AuditLog.objects.select_related("user")
    serializer_class = s.AuditLogSerializer
    permission_classes = [role_permission("admin")]


@api_view(["GET"])
@permission_classes([role_permission(read_roles=("customs", "warehouse"))])
def dashboard(request):
    now = timezone.now()
    stale_cut = now - timezone.timedelta(minutes=settings.GPS_STALE_MINUTES)
    active = m.Trip.objects.filter(status__in=m.Trip.ACTIVE_STATES)
    stale = [t.trip_number for t in active.filter(status__in=["active", "at_border"])
             if not t.locations.filter(recorded_at__gte=stale_cut).exists()]
    return Response({
        "bookings_by_status": dict(m.ImportBooking.objects.values_list("status").annotate(n=Count("id"))),
        "active_trips": active.count(),
        "trips_at_border": active.filter(status="at_border").count(),
        "packages_in_warehouse": m.Package.objects.filter(status__in=["received", "ready_to_dispatch",
                                                                       "ready_to_collect"]).count(),
        "open_exceptions": m.WarehouseMovement.objects.filter(result__in=["missing", "extra", "damaged"],
                                                              resolved=False).count(),
        "customs_pending": m.CustomsRecord.objects.exclude(status="cleared").count(),
        "stale_gps_trips": stale,
        "recent_events": s.TrackingEventSerializer(m.TrackingEvent.objects.all()[:10], many=True).data,
    })


@api_view(["GET"])
@permission_classes([role_permission(read_roles=("warehouse", "delivery"))])
def customer_inventory(request, customer_id):
    pkgs = m.Package.objects.filter(booking__customer_id=customer_id).exclude(status="delivered")
    return Response(s.PackageSerializer(pkgs, many=True).data)


@api_view(["GET"])
@permission_classes([AllowAny])
def public_tracking(request, token):
    """Read-only, booking-scoped, approved fields only."""
    tok = m.PublicTrackingToken.objects.filter(token=token).select_related("booking").first()
    if not tok or not tok.is_valid():
        return Response({"detail": "Tracking link is invalid or expired."}, status=404)
    b = tok.booking
    events = b.events.filter(customer_visible=True).order_by("created_at")
    return Response({
        "booking_number": b.booking_number,
        "status": b.get_status_display(),
        "packages": b.packages.count(),
        "packages_delivered": b.packages.filter(status="delivered").count(),
        "timeline": [{"event": e.get_kind_display(), "location": e.location_name, "at": e.created_at}
                     for e in events],
        "note": "Location shown is the last verified checkpoint. GPS is not proof of customs clearance.",
    })
