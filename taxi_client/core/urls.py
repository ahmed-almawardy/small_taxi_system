from django.urls import path, include
from rest_framework.routers import DefaultRouter

from core.views import ClientViewSet


app_name = "core"

client_router = DefaultRouter()
client_router.register("client", ClientViewSet)


urlpatterns = [
    path("", include(client_router.urls)),
]
