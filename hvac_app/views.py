"""
Django template views for the HVAC web dashboard.
"""

import logging
from datetime import timedelta

from django.db.models import Avg, Count
from django.shortcuts import render, get_object_or_404
from django.utils import timezone

from .models import ACAlgorithmVersion, HVACDevice, SensorReading, EnergyEvaluation

logger = logging.getLogger(__name__)


def dashboard(request):
    """Main dashboard with summary statistics and recent activity."""
    now = timezone.now()
    last_24h = now - timedelta(hours=24)

    context = {
        "total_devices": HVACDevice.objects.count(),
        "online_devices": HVACDevice.objects.filter(is_online=True).count(),
        "total_algorithms": ACAlgorithmVersion.objects.count(),
        "active_algorithms": ACAlgorithmVersion.objects.filter(is_active=True).count(),
        "total_evaluations": EnergyEvaluation.objects.count(),
        "readings_24h": SensorReading.objects.filter(timestamp__gte=last_24h).count(),
        "recent_evaluations": (
            EnergyEvaluation.objects
            .select_related("algorithm", "device")
            .order_by("-created_at")[:5]
        ),
        "devices": HVACDevice.objects.select_related("algorithm").all()[:10],
        "avg_cop": (
            EnergyEvaluation.objects.aggregate(avg=Avg("cop"))["avg"] or 0
        ),
    }
    return render(request, "dashboard.html", context)


def algorithm_list(request):
    """List all algorithm versions."""
    algorithms = (
        ACAlgorithmVersion.objects
        .annotate(
            device_count=Count("devices"),
            eval_count=Count("evaluations"),
            avg_cop=Avg("evaluations__cop"),
        )
        .order_by("-is_active", "-created_at")
    )
    return render(request, "algorithms/list.html", {"algorithms": algorithms})


def algorithm_detail(request, pk):
    """Algorithm version detail with evaluation history."""
    algorithm = get_object_or_404(ACAlgorithmVersion, pk=pk)
    evaluations = (
        algorithm.evaluations
        .select_related("device")
        .order_by("-created_at")[:20]
    )
    devices = algorithm.devices.all()
    avg_cop = algorithm.evaluations.aggregate(avg=Avg("cop"))["avg"] or 0

    context = {
        "algorithm": algorithm,
        "evaluations": evaluations,
        "devices": devices,
        "avg_cop": avg_cop,
    }
    return render(request, "algorithms/detail.html", context)


def device_list(request):
    """Device grid with online/offline status."""
    devices = HVACDevice.objects.select_related("algorithm").annotate(
        reading_count=Count("readings"),
        eval_count=Count("evaluations"),
    ).order_by("-is_online", "name")
    return render(request, "devices/list.html", {"devices": devices})


def device_detail(request, pk):
    """Device detail with recent readings."""
    device = get_object_or_404(
        HVACDevice.objects.select_related("algorithm"), pk=pk,
    )
    now = timezone.now()
    readings = device.readings.filter(
        timestamp__gte=now - timedelta(hours=24),
    ).order_by("-timestamp")[:50]
    evaluations = device.evaluations.select_related("algorithm")[:10]

    context = {
        "device": device,
        "readings": readings,
        "evaluations": evaluations,
    }
    return render(request, "devices/detail.html", context)


def calculator_view(request):
    """Interactive energy efficiency calculator page."""
    devices = HVACDevice.objects.all()
    algorithms = ACAlgorithmVersion.objects.filter(is_active=True)
    return render(request, "calculator/index.html", {
        "devices": devices,
        "algorithms": algorithms,
    })


def evaluation_list(request):
    """Evaluation history with efficiency grades."""
    evaluations = (
        EnergyEvaluation.objects
        .select_related("algorithm", "device")
        .order_by("-created_at")[:100]
    )
    return render(request, "evaluations/list.html", {"evaluations": evaluations})
