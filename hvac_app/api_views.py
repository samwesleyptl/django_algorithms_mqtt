"""
REST API views for HVAC energy efficiency platform.

Provides endpoints for:
    - AC algorithm version CRUD and activation
    - HVAC device management
    - Sensor readings retrieval
    - Performance evaluation triggering
    - Energy efficiency calculations
    - Dashboard statistics
"""

import logging
from datetime import timedelta

from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ACAlgorithmVersion, HVACDevice, SensorReading, EnergyEvaluation
from .serializers import (
    ACAlgorithmVersionSerializer,
    ACAlgorithmVersionCreateSerializer,
    HVACDeviceSerializer,
    HVACDeviceCreateSerializer,
    SensorReadingSerializer,
    EnergyEvaluationSerializer,
    EvaluateAlgorithmSerializer,
    CalculatorInputSerializer,
    CompareAlgorithmsSerializer,
)
from .services.energy_calculator import EnergyEfficiencyCalculator

logger = logging.getLogger(__name__)


# ═════════════════════════════════════════════════════════════════════════════
#  Algorithm Endpoints
# ═════════════════════════════════════════════════════════════════════════════

class AlgorithmListCreateView(APIView):
    """
    GET  /api/v1/algorithms/      → List all algorithm versions
    POST /api/v1/algorithms/      → Create a new algorithm version
    """

    def get(self, request):
        algorithms = ACAlgorithmVersion.objects.all()

        # Optional filters
        is_active = request.query_params.get("is_active")
        if is_active is not None:
            algorithms = algorithms.filter(is_active=is_active.lower() == "true")

        name = request.query_params.get("name")
        if name:
            algorithms = algorithms.filter(name__icontains=name)

        serializer = ACAlgorithmVersionSerializer(algorithms, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = ACAlgorithmVersionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        algorithm = serializer.save()
        return Response(
            ACAlgorithmVersionSerializer(algorithm).data,
            status=status.HTTP_201_CREATED,
        )


class AlgorithmDetailView(APIView):
    """
    GET    /api/v1/algorithms/<id>/   → Retrieve algorithm details
    PUT    /api/v1/algorithms/<id>/   → Update algorithm
    DELETE /api/v1/algorithms/<id>/   → Delete algorithm
    """

    def _get_algorithm(self, pk):
        try:
            return ACAlgorithmVersion.objects.get(pk=pk)
        except ACAlgorithmVersion.DoesNotExist:
            return None

    def get(self, request, pk):
        algorithm = self._get_algorithm(pk)
        if not algorithm:
            return Response(
                {"error": "Algorithm not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = ACAlgorithmVersionSerializer(algorithm)
        return Response(serializer.data)

    def put(self, request, pk):
        algorithm = self._get_algorithm(pk)
        if not algorithm:
            return Response(
                {"error": "Algorithm not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = ACAlgorithmVersionCreateSerializer(
            algorithm, data=request.data, partial=True,
        )
        serializer.is_valid(raise_exception=True)
        algorithm = serializer.save()
        return Response(ACAlgorithmVersionSerializer(algorithm).data)

    def delete(self, request, pk):
        algorithm = self._get_algorithm(pk)
        if not algorithm:
            return Response(
                {"error": "Algorithm not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        algorithm.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AlgorithmActivateView(APIView):
    """
    POST /api/v1/algorithms/<id>/activate/
    Set this algorithm as active, deactivating all others with the same name.
    """

    def post(self, request, pk):
        try:
            algorithm = ACAlgorithmVersion.objects.get(pk=pk)
        except ACAlgorithmVersion.DoesNotExist:
            return Response(
                {"error": "Algorithm not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Deactivate siblings
        ACAlgorithmVersion.objects.filter(name=algorithm.name).update(
            is_active=False,
        )
        algorithm.is_active = True
        algorithm.save(update_fields=["is_active", "updated_at"])

        return Response({
            "message": f"{algorithm} activated.",
            "algorithm": ACAlgorithmVersionSerializer(algorithm).data,
        })


# ═════════════════════════════════════════════════════════════════════════════
#  Device Endpoints
# ═════════════════════════════════════════════════════════════════════════════

class DeviceListCreateView(APIView):
    """
    GET  /api/v1/devices/     → List all devices
    POST /api/v1/devices/     → Register a new device
    """

    def get(self, request):
        devices = HVACDevice.objects.select_related("algorithm").all()

        # Optional filters
        device_type = request.query_params.get("type")
        if device_type:
            devices = devices.filter(device_type=device_type)

        is_online = request.query_params.get("is_online")
        if is_online is not None:
            devices = devices.filter(is_online=is_online.lower() == "true")

        serializer = HVACDeviceSerializer(devices, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = HVACDeviceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        device = serializer.save()
        return Response(
            HVACDeviceSerializer(device).data,
            status=status.HTTP_201_CREATED,
        )


class DeviceDetailView(APIView):
    """
    GET /api/v1/devices/<id>/     → Device detail
    PUT /api/v1/devices/<id>/     → Update device
    """

    def _get_device(self, pk):
        try:
            return HVACDevice.objects.select_related("algorithm").get(pk=pk)
        except HVACDevice.DoesNotExist:
            return None

    def get(self, request, pk):
        device = self._get_device(pk)
        if not device:
            return Response(
                {"error": "Device not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = HVACDeviceSerializer(device)
        return Response(serializer.data)

    def put(self, request, pk):
        device = self._get_device(pk)
        if not device:
            return Response(
                {"error": "Device not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = HVACDeviceCreateSerializer(
            device, data=request.data, partial=True,
        )
        serializer.is_valid(raise_exception=True)
        device = serializer.save()
        return Response(HVACDeviceSerializer(device).data)


class DeviceReadingsView(APIView):
    """
    GET /api/v1/devices/<id>/readings/
    Returns recent sensor readings for a device.
    Query params: ?limit=100&hours=24
    """

    def get(self, request, pk):
        try:
            device = HVACDevice.objects.get(pk=pk)
        except HVACDevice.DoesNotExist:
            return Response(
                {"error": "Device not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        limit = int(request.query_params.get("limit", 100))
        hours = int(request.query_params.get("hours", 24))
        since = timezone.now() - timedelta(hours=hours)

        readings = SensorReading.objects.filter(
            device=device, timestamp__gte=since,
        ).order_by("-timestamp")[:limit]

        serializer = SensorReadingSerializer(readings, many=True)
        return Response({
            "device": device.name,
            "device_id": device.device_id,
            "count": len(serializer.data),
            "readings": serializer.data,
        })


# ═════════════════════════════════════════════════════════════════════════════
#  Evaluation Endpoints
# ═════════════════════════════════════════════════════════════════════════════

class EvaluateAlgorithmView(APIView):
    """
    POST /api/v1/evaluate/
    Trigger a performance evaluation for an algorithm on a device.
    """

    def post(self, request):
        serializer = EvaluateAlgorithmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        calculator = EnergyEfficiencyCalculator()
        try:
            result = calculator.evaluate_algorithm(
                algorithm_id=serializer.validated_data["algorithm_id"],
                device_id=serializer.validated_data["device_id"],
                period_start=serializer.validated_data["period_start"],
                period_end=serializer.validated_data["period_end"],
            )
        except (ValueError, Exception) as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(result, status=status.HTTP_201_CREATED)


class CompareAlgorithmsView(APIView):
    """
    POST /api/v1/evaluate/compare/
    Compare multiple algorithms on the same device and time period.
    """

    def post(self, request):
        serializer = CompareAlgorithmsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        calculator = EnergyEfficiencyCalculator()
        result = calculator.compare_algorithms(
            algorithm_ids=serializer.validated_data["algorithm_ids"],
            device_id=serializer.validated_data["device_id"],
            period_start=serializer.validated_data["period_start"],
            period_end=serializer.validated_data["period_end"],
        )
        return Response(result)


class EvaluationListView(APIView):
    """
    GET /api/v1/evaluations/
    List past evaluations with optional filters.
    """

    def get(self, request):
        evaluations = EnergyEvaluation.objects.select_related(
            "algorithm", "device",
        ).all()

        # Filters
        algorithm_id = request.query_params.get("algorithm_id")
        if algorithm_id:
            evaluations = evaluations.filter(algorithm_id=algorithm_id)

        device_id = request.query_params.get("device_id")
        if device_id:
            evaluations = evaluations.filter(device_id=device_id)

        grade = request.query_params.get("grade")
        if grade:
            evaluations = evaluations.filter(efficiency_grade=grade.upper())

        serializer = EnergyEvaluationSerializer(evaluations[:100], many=True)
        return Response(serializer.data)


class EvaluationDetailView(APIView):
    """
    GET /api/v1/evaluations/<id>/
    """

    def get(self, request, pk):
        try:
            evaluation = EnergyEvaluation.objects.select_related(
                "algorithm", "device",
            ).get(pk=pk)
        except EnergyEvaluation.DoesNotExist:
            return Response(
                {"error": "Evaluation not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = EnergyEvaluationSerializer(evaluation)
        return Response(serializer.data)


# ═════════════════════════════════════════════════════════════════════════════
#  Calculator Endpoint
# ═════════════════════════════════════════════════════════════════════════════

class CalculatorView(APIView):
    """
    POST /api/v1/calculator/
    Calculate potential energy savings from efficiency improvements.
    """

    def post(self, request):
        serializer = CalculatorInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        calculator = EnergyEfficiencyCalculator()
        try:
            result = calculator.calculate_savings_potential(
                device_id=serializer.validated_data["device_id"],
                current_cop=serializer.validated_data["current_cop"],
                target_cop=serializer.validated_data["target_cop"],
                monthly_energy_kwh=serializer.validated_data["monthly_energy_kwh"],
                cost_per_kwh=serializer.validated_data.get(
                    "cost_per_kwh", 0.12,
                ),
            )
        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(result)


# ═════════════════════════════════════════════════════════════════════════════
#  Dashboard Stats
# ═════════════════════════════════════════════════════════════════════════════

class DashboardStatsView(APIView):
    """
    GET /api/v1/dashboard/stats/
    Returns summary statistics for the dashboard.
    """

    def get(self, request):
        now = timezone.now()
        last_24h = now - timedelta(hours=24)

        total_devices = HVACDevice.objects.count()
        online_devices = HVACDevice.objects.filter(is_online=True).count()
        total_algorithms = ACAlgorithmVersion.objects.count()
        active_algorithms = ACAlgorithmVersion.objects.filter(
            is_active=True,
        ).count()
        total_evaluations = EnergyEvaluation.objects.count()

        avg_cop_result = EnergyEvaluation.objects.aggregate(avg_cop=Avg("cop"))
        avg_cop = float(avg_cop_result["avg_cop"] or 0)

        total_readings_24h = SensorReading.objects.filter(
            timestamp__gte=last_24h,
        ).count()

        # Best performing algorithm (highest average COP)
        best = (
            EnergyEvaluation.objects
            .values("algorithm__name", "algorithm__version")
            .annotate(avg_cop=Avg("cop"), eval_count=Count("id"))
            .order_by("-avg_cop")
            .first()
        )
        best_algorithm = None
        if best:
            best_algorithm = {
                "name": best["algorithm__name"],
                "version": best["algorithm__version"],
                "avg_cop": float(best["avg_cop"]),
                "evaluation_count": best["eval_count"],
            }

        return Response({
            "total_devices": total_devices,
            "online_devices": online_devices,
            "total_algorithms": total_algorithms,
            "active_algorithms": active_algorithms,
            "total_evaluations": total_evaluations,
            "avg_cop": round(avg_cop, 3),
            "total_readings_24h": total_readings_24h,
            "best_algorithm": best_algorithm,
        })
