from django.urls import path

from . import views

app_name = 'catalog'

urlpatterns = [
    path('', views.tea_list, name='tea_list'),
    path('teas/<int:pk>/', views.tea_detail, name='tea_detail'),
    path('origins/', views.origin_list, name='origin_list'),
    path('origins/<int:pk>/', views.origin_detail, name='origin_detail'),
]
