from django.urls import path
from . import views

app_name = 'bot'

urlpatterns = [
    path('', views.index, name='index'),
    path('api/face_auth/', views.api_face_auth, name='api_face_auth'),
    path('api/barcode_scan/', views.api_barcode_scan, name='api_barcode_scan'),
    path('api/chat/', views.api_chat, name='api_chat'),
    path('api/search/', views.api_search, name='api_search'),
    path('api/issue/', views.api_issue, name='api_issue'),
    path('api/return/', views.api_return, name='api_return'),
]
