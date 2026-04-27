"""
Generate sample data for development and demonstration.

Usage:
    python manage.py shell < scripts/generate_sample_data.py
"""

import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from hvac_app.models import (
    ACAlgorithmVersion, HVACDevice, SensorReading, EnergyEvaluation,
)

print("Generating sample data...")

# ── Algorithms ────────────────────────────────────────────────────────────
algorithms = [
    ACAlgorithmVersion.objects.get_or_create(
        name="Adaptive PID Controller", version="1.0.0",
        defaults={
            "description": "Classical PID controller with adaptive gain scheduling based on outdoor temperature and occupancy.",
            "parameters": {"kp": 1.2, "ki": 0.5, "kd": 0.1, "deadband": 0.5},
            "is_active": True,
        }
    )[0],
    ACAlgorithmVersion.objects.get_or_create(
        name="Adaptive PID Controller", version="2.0.0",
        defaults={
            "description": "Enhanced PID with predictive setpoint adjustment and humidity compensation.",
            "parameters": {"kp": 1.5, "ki": 0.4, "kd": 0.15, "deadband": 0.3, "humidity_comp": True},
            "is_active": False,
        }
    )[0],
    ACAlgorithmVersion.objects.get_or_create(
        name="Neural Net Controller", version="1.0.0",
        defaults={
            "description": "LSTM-based predictive controller trained on historical occupancy and weather patterns.",
            "parameters": {"model": "lstm", "lookback_hours": 24, "epochs": 200, "hidden_units": 64},
            "is_active": False,
        }
    )[0],
    ACAlgorithmVersion.objects.get_or_create(
        name="Fuzzy Logic Controller", version="1.0.0",
        defaults={
            "description": "Fuzzy inference system for multi-zone comfort optimization.",
            "parameters": {"rules": 25, "defuzz_method": "centroid", "zones": 4},
            "is_active": False,
        }
    )[0],
]
print(f"  Created {len(algorithms)} algorithms")

# ── Devices ───────────────────────────────────────────────────────────────
devices_data = [
    ("hvac-001", "Office Floor 1 AC", "Building A, Floor 1", "5.0", "split"),
    ("hvac-002", "Office Floor 2 AC", "Building A, Floor 2", "5.0", "split"),
    ("hvac-003", "Server Room AC", "Building A, Basement", "12.0", "central"),
    ("hvac-004", "Conference Room AC", "Building B, Floor 1", "3.5", "split"),
    ("hvac-005", "VRF System Main", "Building C", "25.0", "vrf"),
    ("hvac-006", "Executive Suite AC", "Building A, Floor 5", "7.5", "split"),
]

devices = []
for did, name, loc, cap, dtype in devices_data:
    d, _ = HVACDevice.objects.get_or_create(
        device_id=did,
        defaults={
            "name": name, "location": loc,
            "capacity_kw": Decimal(cap), "device_type": dtype,
            "algorithm": algorithms[0], "is_online": True,
            "last_seen": timezone.now(),
        }
    )
    devices.append(d)
print(f"  Created {len(devices)} devices")

# ── Sensor Readings ───────────────────────────────────────────────────────
now = timezone.now()
readings_count = 0
for device in devices[:3]:
    readings = []
    for i in range(96):  # 15-min intervals for 24h
        t = now - timedelta(minutes=15 * (95 - i))
        readings.append(SensorReading(
            device=device, timestamp=t,
            indoor_temp=Decimal(str(round(23.0 + (i % 8) * 0.3, 2))),
            outdoor_temp=Decimal(str(round(34.0 - (i % 6) * 0.4, 2))),
            humidity=Decimal(str(round(50.0 + (i % 10), 2))),
            power_consumption_kw=Decimal(str(round(1.8 + (i % 5) * 0.25, 3))),
            compressor_status=(i % 3 != 0),
            setpoint_temp=Decimal("24.0"),
            fan_speed=2,
        ))
    SensorReading.objects.bulk_create(readings, ignore_conflicts=True)
    readings_count += len(readings)
print(f"  Created {readings_count} sensor readings")

# ── Evaluations ───────────────────────────────────────────────────────────
evals_data = [
    (algorithms[0], devices[0], "3.200", "10.917", "12.500", "42.5", "0.65", "16.5", "B"),
    (algorithms[0], devices[1], "3.800", "12.966", "14.100", "38.2", "0.45", "15.2", "B"),
    (algorithms[1], devices[0], "4.100", "13.990", "15.200", "35.1", "0.38", "14.0", "A"),
    (algorithms[2], devices[2], "4.500", "15.355", "16.800", "98.5", "0.22", "20.1", "A"),
    (algorithms[3], devices[3], "2.800", "9.554", "10.500", "28.5", "0.95", "12.5", "C"),
]

for alg, dev, cop, eer, seer, energy, comfort, runtime, grade in evals_data:
    EnergyEvaluation.objects.get_or_create(
        algorithm=alg, device=dev, efficiency_grade=grade,
        defaults={
            "evaluation_period_start": now - timedelta(days=7),
            "evaluation_period_end": now,
            "cop": Decimal(cop), "eer": Decimal(eer), "seer": Decimal(seer),
            "total_energy_kwh": Decimal(energy),
            "avg_comfort_deviation": Decimal(comfort),
            "runtime_hours": Decimal(runtime),
        }
    )
print(f"  Created {len(evals_data)} evaluations")

print("Sample data generation complete!")
