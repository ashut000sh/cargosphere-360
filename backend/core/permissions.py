from rest_framework.permissions import SAFE_METHODS, BasePermission

OFFICE = {"admin", "operations"}


def role_permission(*roles, read_roles=()):
    """Write access for `roles` (+ admin/operations); read access additionally for `read_roles`."""
    allowed_write = set(roles) | OFFICE
    allowed_read = allowed_write | set(read_roles)

    class _P(BasePermission):
        def has_permission(self, request, view):
            u = request.user
            if not (u and u.is_authenticated):
                return False
            if u.is_superuser:
                return True
            return u.role in (allowed_read if request.method in SAFE_METHODS else allowed_write)

    _P.__name__ = f"Role_{'_'.join(sorted(allowed_write))}"
    return _P
