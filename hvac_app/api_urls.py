"""
API URL routing for HVAC energy efficiency platform.
"""

from django.urls import path
from . import api_views

urlpatterns = [
    # ── Algorithms ────────────────────────────────────────────────────────
    path(
        "algorithms/",
        api_views.AlgorithmListCreateView.as_view(),
        name="api-algorithm-list",
    ),
    path(
        "algorithms/<int:pk>/",
        api_views.AlgorithmDetailView.as_view(),
        name="api-algorithm-detail",
    ),
    path(
        "algorithms/<int:pk>/activate/",
        api_views.AlgorithmActivateView.as_view(),
        name="api-algorithm-activate",
    ),

    # ── Devices ───────────────────────────────────────────────────────────
    path(
        "devices/",
        api_views.DeviceListCreateView.as_view(),
        name="api-device-list",
    ),
    path(
        "devices/<int:pk>/",
        api_views.DeviceDetailView.as_view(),
        name="api-device-detail",
    ),
    path(
        "devices/<int:pk>/readings/",
        api_views.DeviceReadingsView.as_view(),
        name="api-device-readings",
    ),

    # ── Evaluations ───────────────────────────────────────────────────────
    path(
        "evaluate/",
        api_views.EvaluateAlgorithmView.as_view(),
        name="api-evaluate",
    ),
    path(
        "evaluate/compare/",
        api_views.CompareAlgorithmsView.as_view(),
        name="api-evaluate-compare",
    ),
    path(
        "evaluations/",
        api_views.EvaluationListView.as_view(),
        name="api-evaluation-list",
    ),
    path(
        "evaluations/<int:pk>/",
        api_views.EvaluationDetailView.as_view(),
        name="api-evaluation-detail",
    ),

    # ── Calculator ────────────────────────────────────────────────────────
    path(
        "calculator/",
        api_views.CalculatorView.as_view(),
        name="api-calculator",
    ),

    # ── Dashboard ─────────────────────────────────────────────────────────
    path(
        "dashboard/stats/",
        api_views.DashboardStatsView.as_view(),
        name="api-dashboard-stats",
    ),
]
