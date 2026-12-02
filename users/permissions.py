from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """Доступ лише для ролі «адміністратор». Можна використовувати в catalog і orders."""
    message = 'Потрібна роль адміністратора.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_admin)


class IsOwnerOrAdmin(BasePermission):
    """Об'єкт належить користувачу (поле user) або користувач — адміністратор."""

    def has_object_permission(self, request, view, obj):
        if request.user.is_admin:
            return True
        return getattr(obj, 'user', obj) == request.user
