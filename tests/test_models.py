"""
Tests for HVAC database models.
"""

import pytest
from decimal import Decimal
from django.db import IntegrityError
from django.utils import timezone

from hvac_app.models import (
    ACAlgorithmVersion,
    HVACDevice,
    SensorReading,
    EnergyEvaluation,
)


@pytest.mark.django_db
class TestACAlgorithmVersion:
    def test_create_algorithm(self, algorithm):
        assert algorithm.pk is not None
        assert algorithm.name == "Adaptive PID Controller"
        assert algorithm.version == "1.0.0"
        assert algorithm.is_active is True

    def test_str_representation(self, algorithm):
        assert "Adaptive PID Controller" in str(algorithm)
        assert "v1.0.0" in str(algorithm)
        assert "✓" in str(algorithm)  # active marker

    def test_unique_name_version(self, algorithm):
        with pytest.raises(IntegrityError):
            ACAlgorithmVersion.objects.create(
                name="Adaptive PID Controller",
                version="1.0.0",
            )

    def test_parameters_json(self, algorithm):
        assert algorithm.parameters["kp"] == 1.2
        assert "ki" in algorithm.parameters


@pytest.mark.django_db
class TestHVACDevice:
    def test_create_device(self, device):
        assert device.pk is not None
        assert device.device_id == "hvac-unit-001"
        assert device.is_online is True

    def test_device_algorithm_relation(self, device, algorithm):
        assert device.algorithm == algorithm
        assert device in algorithm.devices.all()

    def test_device_type_choices(self, device):
        assert device.device_type == "split"
        assert device.get_device_type_display() == "Split AC"


@pytest.mark.django_db
class TestSensorReading:
    def test_create_readings(self, sensor_readings):
        assert len(sensor_readings) == 48

    def test_reading_device_relation(self, sensor_readings, device):
        count = SensorReading.objects.filter(device=device).count()
        assert count == 48

    def test_reading_ordering(self, sensor_readings):
        readings = SensorReading.objects.all()
        timestamps = [r.timestamp for r in readings]
        assert timestamps == sorted(timestamps, reverse=True)


@pytest.mark.django_db
class TestEnergyEvaluation:
    def test_create_evaluation(self, algorithm, device):
        now = timezone.now()
        evaluation = EnergyEvaluation.objects.create(
            algorithm=algorithm,
            device=device,
            evaluation_period_start=now - timezone.timedelta(hours=24),
            evaluation_period_end=now,
            cop=Decimal("3.500"),
            eer=Decimal("11.943"),
            seer=Decimal("13.200"),
            total_energy_kwh=Decimal("48.500"),
            avg_comfort_deviation=Decimal("0.75"),
            runtime_hours=Decimal("18.50"),
            efficiency_grade="B",
        )
        assert evaluation.pk is not None
        assert evaluation.efficiency_grade == "B"
        assert "B" in str(evaluation)
