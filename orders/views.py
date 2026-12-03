from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.permissions import IsAdminRole

from . import services
from .models import CartItem, Order
from .serializers import CartItemSerializer, CheckoutSerializer, OrderSerializer, StatusSerializer


class CartViewSet(viewsets.ModelViewSet):
    """Кошик поточного користувача. Повторне додавання чаю збільшує кількість."""
    serializer_class = CartItemSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        return CartItem.objects.filter(user=self.request.user).select_related('tea')

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tea, qty = serializer.validated_data['tea'], serializer.validated_data['quantity']
        item = CartItem.objects.filter(user=request.user, tea=tea).first()
        if item:
            serializer = self.get_serializer(item, data={'tea': tea.pk, 'quantity': item.quantity + qty})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        serializer.save(user=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['delete'])
    def clear(self, request):
        self.get_queryset().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrderViewSet(mixins.ListModelMixin,
                   mixins.RetrieveModelMixin,
                   mixins.CreateModelMixin,
                   viewsets.GenericViewSet):
    """
    Покупець бачить лише свої замовлення, адміністратор — усі.
    POST /orders/ оформлює замовлення з кошика.
    """
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Order.objects.select_related('user').prefetch_related('items')
        if not self.request.user.is_admin:
            qs = qs.filter(user=self.request.user)
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    def create(self, request, *args, **kwargs):
        data = CheckoutSerializer(data=request.data, context={'request': request})
        data.is_valid(raise_exception=True)
        try:
            order = services.checkout(request.user, **data.validated_data)
        except services.OrderError as e:
            raise ValidationError({'detail': str(e)})
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['patch'], permission_classes=[IsAdminRole])
    def status(self, request, pk=None):
        order = get_object_or_404(Order, pk=pk)
        data = StatusSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return self._change(order, data.validated_data['status'])

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        order = self.get_object()  # чуже замовлення покупцю не видно → 404
        if not request.user.is_admin and order.status != Order.Status.NEW:
            raise PermissionDenied('Скасувати можна лише нове замовлення. Зверніться до магазину.')
        return self._change(order, Order.Status.CANCELLED)

    def _change(self, order, new_status):
        try:
            order = services.change_status(order, new_status)
        except services.OrderError as e:
            raise ValidationError({'status': str(e)})
        return Response(OrderSerializer(order).data)
