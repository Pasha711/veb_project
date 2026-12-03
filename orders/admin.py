from django.contrib import admin, messages

from . import services
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('tea', 'tea_name', 'price', 'quantity')
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'status', 'total', 'created_at')
    list_filter = ('status',)
    search_fields = ('id', 'user__email', 'phone', 'full_name')
    inlines = [OrderItemInline]
    readonly_fields = ('user', 'subtotal', 'bonus_used', 'total', 'bonus_accrued', 'created_at', 'updated_at')

    def has_add_permission(self, request):
        return False  # замовлення створюються лише через кошик

    def save_model(self, request, obj, form, change):
        # статус змінюємо через сервіс, щоб спрацювали бонуси й лист
        new_status = obj.status
        if change and 'status' in form.changed_data:
            obj.status = form.initial['status']
            super().save_model(request, obj, form, change)
            try:
                services.change_status(obj, new_status)
            except services.OrderError as e:
                messages.error(request, str(e))
            obj.refresh_from_db()
        else:
            super().save_model(request, obj, form, change)
