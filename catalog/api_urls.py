from rest_framework.routers import SimpleRouter

from . import api_views

router = SimpleRouter()
router.register('teas', api_views.TeaViewSet, basename='tea')
router.register('origins', api_views.OriginViewSet, basename='origin')
router.register('flavor-notes', api_views.FlavorNoteViewSet, basename='flavor-note')

urlpatterns = router.urls
