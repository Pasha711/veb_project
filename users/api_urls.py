from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenBlacklistView, TokenRefreshView

from . import api_views

router = DefaultRouter()
router.register('users', api_views.UserViewSet, basename='user')

urlpatterns = [
    path('auth/register/', api_views.RegisterView.as_view(), name='api-register'),
    path('auth/token/', api_views.LoginView.as_view(), name='api-token'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='api-token-refresh'),
    path('auth/logout/', TokenBlacklistView.as_view(), name='api-logout'),
    path('users/me/', api_views.MeView.as_view(), name='api-me'),
    path('users/me/bonus/', api_views.MyBonusView.as_view(), name='api-my-bonus'),
    path('users/me/password/', api_views.PasswordChangeView.as_view(), name='api-password-change'),
] + router.urls
