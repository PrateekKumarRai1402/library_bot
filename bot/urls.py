from django.urls import path

from .api import (
    BookLoanView,
    CatalogView,
    GatekeeperAuthView,
    SessionStatusView,
)
from .views import index

app_name = 'bot'

urlpatterns = [
    path('', index, name='index'),
    path('api/v1/gatekeeper/face-auth/', GatekeeperAuthView.as_view(), name='gatekeeper_face_auth'),
    path('api/v1/lending/checkout/', BookLoanView.as_view(), name='book_lending_checkout'),
    path('api/v1/session/status/', SessionStatusView.as_view(), name='session_status'),
    path('api/v1/catalog/', CatalogView.as_view(), name='catalog'),
]
