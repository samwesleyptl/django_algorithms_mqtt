"""
Web URL routing for HVAC dashboard pages.
"""

from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("algorithms/", views.algorithm_list, name="algorithm-list"),
    path("algorithms/<int:pk>/", views.algorithm_detail, name="algorithm-detail"),
    path("devices/", views.device_list, name="device-list"),
    path("devices/<int:pk>/", views.device_detail, name="device-detail"),
    path("calculator/", views.calculator_view, name="calculator"),
    path("evaluations/", views.evaluation_list, name="evaluation-list"),
]
