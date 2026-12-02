from django.contrib import admin
from django.db.models import Count

from .models import FlavorNote, Origin, Tea


@admin.register(Origin)
class OriginAdmin(admin.ModelAdmin):
    list_display = ('country', 'region', 'tea_count')
    search_fields = ('country', 'region')

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_tea_count=Count('teas'))

    @admin.display(description='чаїв', ordering='_tea_count')
    def tea_count(self, obj):
        return obj._tea_count


@admin.register(FlavorNote)
class FlavorNoteAdmin(admin.ModelAdmin):
    search_fields = ('name',)


@admin.register(Tea)
class TeaAdmin(admin.ModelAdmin):
    list_display = ('name', 'tea_type', 'origin', 'price', 'stock', 'popularity', 'is_active')
    list_editable = ('price', 'stock', 'is_active')
    list_filter = ('tea_type', 'processing', 'fermentation', 'is_active', 'origin')
    list_select_related = ('origin',)
    search_fields = ('name', 'origin__country', 'origin__region')
    filter_horizontal = ('flavor_notes',)
    readonly_fields = ('popularity', 'created_at')
    fieldsets = (
        (None, {'fields': ('name', 'description', 'is_active')}),
        ('Характеристики', {'fields': ('tea_type', 'origin', 'processing', 'fermentation', 'flavor_notes')}),
        ('Продаж', {'fields': ('price', 'weight_grams', 'stock', 'popularity', 'created_at')}),
    )
