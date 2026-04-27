"""Shared pytest fixtures for HVAC tests."""

import pytest
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone


@pytest.fixture
def algorithm(db):
    """Create a sample AC algorithm version."""
    from hvac_app.models import ACAlgorithmVersion
    return ACAlgorithmVersion.objects.create(
        name="Adaptive PID Controller",
        version="1.0.0",
        description="PID-based adaptive temperature controller",
        parameters={
            "kp": 1.2,
            "ki": 0.5,
            "kd": 0.1,
            "setpoint_offset": 0.5,
        },
        is_active=True,
    )


@pytest.fixture
def algorithm_v2(db):
    """Create a second algorithm version for comparison tests."""
    from hvac_app.models import ACAlgorithmVersion
    return ACAlgorithmVersion.objects.create(
        name="Neural Net Controller",
        version="2.0.0",
        description="ML-based predictive controller",
        parameters={"model": "lstm", "lookback": 24, "epochs": 100},
        is_active=False,
    )


@pytest.fixture
def device(db, algorithm):
    """Create a sample HVAC device."""
    from hvac_app.models import HVACDevice
    return HVACDevice.objects.create(
        device_id="hvac-unit-001",
        name="Office Floor 3 AC",
        location="Building A, Floor 3",
        capacity_kw=Decimal("5.0"),
        device_type="split",
        algorithm=algorithm,
        is_online=True,
    )


@pytest.fixture
def sensor_readings(db, device):
    """Create sample sensor readings spanning 24 hours."""
    from hvac_app.models import SensorReading

    now = timezone.now()
    readings = []
    for i in range(48):  # 30-minute intervals
        readings.append(SensorReading(
            device=device,
            timestamp=now - timedelta(minutes=30 * (47 - i)),
            indoor_temp=Decimal(str(23.5 + (i % 5) * 0.3)),
            outdoor_temp=Decimal(str(35.0 - (i % 3) * 0.5)),
            humidity=Decimal(str(55.0 + (i % 7))),
            power_consumption_kw=Decimal(str(2.1 + (i % 4) * 0.2)),
            compressor_status=(i % 3 != 0),
            setpoint_temp=Decimal("24.0"),
            fan_speed=2,
            raw_payload={"test": True, "reading": i},
        ))
    SensorReading.objects.bulk_create(readings)
    return readings
