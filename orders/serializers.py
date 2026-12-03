from decimal import Decimal

from rest_framework import serializers

from catalog.models import Tea

from .models import MAX_QUANTITY, CartItem, Order, OrderItem


class CartItemSerializer(serializers.ModelSerializer):
    tea = serializers.PrimaryKeyRelatedField(queryset=Tea.objects.all())
    tea_name = serializers.CharField(source='tea.name', read_only=True)
    price = serializers.DecimalField(source='tea.price', max_digits=8, decimal_places=2, read_only=True)
    quantity = serializers.IntegerField(min_value=1, max_value=MAX_QUANTITY, default=1)
    line_total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = ('id', 'tea', 'tea_name', 'price', 'quantity', 'line_total')

    def validate_tea(self, tea):
        # чай змінювати не можна, лише кількість
        if self.instance is not None and tea != self.instance.tea:
            raise serializers.ValidationError('Щоб змінити чай, видаліть позицію і додайте нову.')
        return tea


class OrderItemSerializer(serializers.ModelSerializer):
    line_total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = ('tea', 'tea_name', 'price', 'quantity', 'line_total')


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Order
        fields = (
            'id', 'user', 'status', 'status_display', 'items',
            'full_name', 'phone', 'city', 'address', 'comment',
            'subtotal', 'bonus_used', 'total', 'bonus_accrued',
            'created_at', 'updated_at',
        )
        read_only_fields = fields


class CheckoutSerializer(serializers.Serializer):
    """Швидке оформлення: ім'я і телефон беремо з профілю, якщо їх не передали."""
    full_name = serializers.CharField(max_length=150, required=False)
    phone = serializers.CharField(max_length=20, required=False)
    city = serializers.CharField(max_length=100)
    address = serializers.CharField(max_length=255)
    comment = serializers.CharField(required=False, allow_blank=True, default='')
    bonus_to_spend = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal('0'), required=False, default=Decimal('0'),
    )

    def validate(self, attrs):
        user = self.context['request'].user
        attrs.setdefault('full_name', user.get_full_name())
        attrs.setdefault('phone', user.phone)
        if not attrs['full_name']:
            raise serializers.ValidationError({'full_name': 'Вкажіть отримувача.'})
        return attrs


class StatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)
