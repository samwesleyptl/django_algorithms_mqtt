"""
Root URL configuration for HVAC Algorithms project.
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("hvac_app.api_urls")),
    path("", include("hvac_app.web_urls")),
    path("", include("django_prometheus.urls")),
]
