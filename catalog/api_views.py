from django.db.models.deletion import ProtectedError
from rest_framework import status, viewsets
from rest_framework.response import Response

from users.permissions import IsAdminOrReadOnly

from .filters import filter_teas
from .models import FlavorNote, Origin, Tea
from .serializers import FlavorNoteSerializer, OriginDetailSerializer, OriginSerializer, TeaSerializer


class ProtectedDestroyMixin:
    protected_message = 'Обʼєкт використовується в інших записах.'

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response({'detail': self.protected_message}, status=status.HTTP_409_CONFLICT)


class TeaViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    serializer_class = TeaSerializer
    permission_classes = [IsAdminOrReadOnly]
    protected_message = 'Чай є в замовленнях. Приховайте його (is_active=false) замість видалення.'

    def get_queryset(self):
        queryset = Tea.objects.select_related('origin').prefetch_related('flavor_notes')
        user = self.request.user
        if not (user.is_authenticated and user.is_admin):
            queryset = queryset.filter(is_active=True)
        if self.action == 'list':
            queryset = filter_teas(queryset, self.request.query_params)
        return queryset


class OriginViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Origin.objects.all()
    permission_classes = [IsAdminOrReadOnly]
    pagination_class = None
    protected_message = 'До регіону привʼязані чаї. Спершу перенесіть або видаліть їх.'

    def get_serializer_class(self):
        return OriginDetailSerializer if self.action == 'retrieve' else OriginSerializer


class FlavorNoteViewSet(viewsets.ModelViewSet):
    queryset = FlavorNote.objects.all()
    serializer_class = FlavorNoteSerializer
    permission_classes = [IsAdminOrReadOnly]
    pagination_class = None
