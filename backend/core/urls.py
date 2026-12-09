from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views as v

router = DefaultRouter()
router.register("users", v.UserViewSet, basename="user")
router.register("customers", v.CustomerViewSet, basename="customer")
router.register("suppliers", v.SupplierViewSet, basename="supplier")
router.register("bookings", v.BookingViewSet, basename="booking")
router.register("packages", v.PackageViewSet, basename="package")
router.register("trucks", v.TruckViewSet, basename="truck")
router.register("trips", v.TripViewSet, basename="trip")
router.register("customs", v.CustomsViewSet, basename="customs")
router.register("documents", v.DocumentViewSet, basename="document")
router.register("warehouses", v.WarehouseViewSet, basename="warehouse")
router.register("warehouse-movements", v.WarehouseMovementViewSet, basename="movement")
router.register("deliveries", v.DeliveryViewSet, basename="delivery")
router.register("audit-logs", v.AuditLogViewSet, basename="audit")

urlpatterns = [
    path("dashboard/", v.dashboard),
    path("customers/<uuid:customer_id>/inventory/", v.customer_inventory),
    path("track/<str:token>/", v.public_tracking),
    path("", include(router.urls)),
]
