from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .forms import SignUpForm
from .models import BonusAccount, User


class BonusAccountInline(admin.StackedInline):
    model = BonusAccount
    can_delete = False
    readonly_fields = ('number', 'created_at')


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    add_form = SignUpForm
    ordering = ('email',)
    list_display = ('email', 'phone', 'first_name', 'last_name', 'role', 'is_staff')
    list_filter = ('role', 'is_staff', 'is_active')
    search_fields = ('email', 'phone', 'first_name', 'last_name')
    inlines = [BonusAccountInline]

    def get_inlines(self, request, obj):
        # рахунок створюється сам у User.save(), на сторінці додавання він не потрібен
        return self.inlines if obj else []

    fieldsets = (
        (None, {'fields': ('email', 'phone', 'password')}),
        ('Особисті дані', {'fields': ('first_name', 'last_name')}),
        ('Права', {'fields': ('role', 'is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Дати', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (None, {'classes': ('wide',), 'fields': ('email', 'phone', 'password1', 'password2')}),
    )


@admin.register(BonusAccount)
class BonusAccountAdmin(admin.ModelAdmin):
    list_display = ('number', 'user', 'balance')
    search_fields = ('number', 'user__email')
    readonly_fields = ('number', 'user', 'created_at')
