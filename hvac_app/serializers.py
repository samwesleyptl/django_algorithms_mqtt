"""
DRF serializers for HVAC models and API input/output.
"""

from datetime import datetime
from rest_framework import serializers
from .models import ACAlgorithmVersion, HVACDevice, SensorReading, EnergyEvaluation


# ─── Algorithm Serializers ────────────────────────────────────────────────────

class ACAlgorithmVersionSerializer(serializers.ModelSerializer):
    device_count = serializers.SerializerMethodField()

    class Meta:
        model = ACAlgorithmVersion
        fields = [
            "id", "name", "version", "description", "parameters",
            "is_active", "device_count", "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def get_device_count(self, obj):
        return obj.devices.count()


class ACAlgorithmVersionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ACAlgorithmVersion
        fields = ["name", "version", "description", "parameters", "is_active"]


# ─── Device Serializers ──────────────────────────────────────────────────────

class HVACDeviceSerializer(serializers.ModelSerializer):
    algorithm_name = serializers.CharField(
        source="algorithm.__str__", read_only=True, default=None,
    )

    class Meta:
        model = HVACDevice
        fields = [
            "id", "device_id", "name", "location", "capacity_kw",
            "device_type", "algorithm", "algorithm_name",
            "is_online", "last_seen", "created_at", "updated_at",
        ]
        read_only_fields = ["is_online", "last_seen", "created_at", "updated_at"]


class HVACDeviceCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = HVACDevice
        fields = [
            "device_id", "name", "location", "capacity_kw",
            "device_type", "algorithm",
        ]


# ─── Sensor Reading Serializers ───────────────────────────────────────────────

class SensorReadingSerializer(serializers.ModelSerializer):
    device_id = serializers.CharField(source="device.device_id", read_only=True)

    class Meta:
        model = SensorReading
        fields = [
            "id", "device", "device_id", "timestamp",
            "indoor_temp", "outdoor_temp", "humidity",
            "power_consumption_kw", "compressor_status",
            "setpoint_temp", "fan_speed",
        ]


# ─── Evaluation Serializers ──────────────────────────────────────────────────

class EnergyEvaluationSerializer(serializers.ModelSerializer):
    algorithm_name = serializers.CharField(
        source="algorithm.__str__", read_only=True,
    )
    device_name = serializers.CharField(
        source="device.name", read_only=True,
    )

    class Meta:
        model = EnergyEvaluation
        fields = [
            "id", "algorithm", "algorithm_name", "device", "device_name",
            "evaluation_period_start", "evaluation_period_end",
            "cop", "eer", "seer", "total_energy_kwh",
            "avg_comfort_deviation", "runtime_hours",
            "efficiency_grade", "notes", "created_at",
        ]
        read_only_fields = ["created_at"]


# ─── Input Serializers (for POST endpoints) ──────────────────────────────────

class EvaluateAlgorithmSerializer(serializers.Serializer):
    algorithm_id = serializers.IntegerField()
    device_id = serializers.IntegerField()
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()

    def validate(self, data):
        if data["period_start"] >= data["period_end"]:
            raise serializers.ValidationError(
                "period_start must be before period_end."
            )
        return data


class CalculatorInputSerializer(serializers.Serializer):
    device_id = serializers.IntegerField()
    current_cop = serializers.DecimalField(max_digits=6, decimal_places=3)
    target_cop = serializers.DecimalField(max_digits=6, decimal_places=3)
    monthly_energy_kwh = serializers.DecimalField(max_digits=10, decimal_places=2)
    cost_per_kwh = serializers.DecimalField(
        max_digits=6, decimal_places=4, default=0.12,
    )


class CompareAlgorithmsSerializer(serializers.Serializer):
    algorithm_ids = serializers.ListField(
        child=serializers.IntegerField(), min_length=2,
    )
    device_id = serializers.IntegerField()
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()

    def validate(self, data):
        if data["period_start"] >= data["period_end"]:
            raise serializers.ValidationError(
                "period_start must be before period_end."
            )
        return data


class DashboardStatsSerializer(serializers.Serializer):
    """Output serializer for dashboard statistics."""
    total_devices = serializers.IntegerField()
    online_devices = serializers.IntegerField()
    total_algorithms = serializers.IntegerField()
    active_algorithms = serializers.IntegerField()
    total_evaluations = serializers.IntegerField()
    avg_cop = serializers.FloatField()
    total_readings_24h = serializers.IntegerField()
    best_algorithm = serializers.DictField(allow_null=True)
