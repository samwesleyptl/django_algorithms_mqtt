"""
Database models for HVAC energy efficiency platform.

Models:
    ACAlgorithmVersion — Algorithm version management with parameter tracking
    HVACDevice         — Registered HVAC units with MQTT device identifiers
    SensorReading      — Real-time sensor data ingested via MQTT
    EnergyEvaluation   — Algorithm performance evaluation results
"""

from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class ACAlgorithmVersion(models.Model):
    """
    Tracks AC control algorithm versions.

    Each version stores its configuration parameters as JSON and can be
    marked as the currently active/deployed version.
    """

    name = models.CharField(
        max_length=200,
        help_text="Algorithm name, e.g. 'Adaptive PID Controller'",
    )
    version = models.CharField(
        max_length=50,
        help_text="Semantic version string, e.g. '2.1.0'",
    )
    description = models.TextField(
        blank=True,
        help_text="Detailed description of the algorithm and its approach",
    )
    parameters = models.JSONField(
        default=dict,
        blank=True,
        help_text="Algorithm configuration parameters as JSON",
    )
    is_active = models.BooleanField(
        default=False,
        help_text="Whether this version is currently deployed",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = ["name", "version"]
        verbose_name = "AC Algorithm Version"
        verbose_name_plural = "AC Algorithm Versions"

    def __str__(self):
        status = " ✓" if self.is_active else ""
        return f"{self.name} v{self.version}{status}"


class HVACDevice(models.Model):
    """
    Registered HVAC unit.

    Each device has a unique MQTT device_id used for topic routing,
    and is optionally assigned a control algorithm.
    """

    DEVICE_TYPES = [
        ("split", "Split AC"),
        ("central", "Central AC"),
        ("vrf", "VRF System"),
        ("window", "Window AC"),
        ("portable", "Portable AC"),
    ]

    device_id = models.CharField(
        max_length=100,
        unique=True,
        help_text="Unique MQTT device identifier",
    )
    name = models.CharField(
        max_length=200,
        help_text="Human-readable device name",
    )
    location = models.CharField(
        max_length=300,
        blank=True,
        help_text="Physical installation location",
    )
    capacity_kw = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(0.1)],
        help_text="Rated cooling capacity in kW",
    )
    device_type = models.CharField(
        max_length=20,
        choices=DEVICE_TYPES,
        default="split",
    )
    algorithm = models.ForeignKey(
        ACAlgorithmVersion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="devices",
        help_text="Currently assigned control algorithm",
    )
    is_online = models.BooleanField(
        default=False,
        help_text="Current online/offline status",
    )
    last_seen = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp of last received data",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "HVAC Device"
        verbose_name_plural = "HVAC Devices"

    def __str__(self):
        status = "🟢" if self.is_online else "🔴"
        return f"{status} {self.name} ({self.device_id})"


class SensorReading(models.Model):
    """
    Real-time HVAC sensor data ingested via MQTT.

    Each reading captures the full environmental and operational state
    of a device at a specific point in time.
    """

    device = models.ForeignKey(
        HVACDevice,
        on_delete=models.CASCADE,
        related_name="readings",
    )
    timestamp = models.DateTimeField(
        db_index=True,
        help_text="Sensor reading timestamp",
    )
    indoor_temp = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        help_text="Indoor temperature in °C",
    )
    outdoor_temp = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        help_text="Outdoor temperature in °C",
    )
    humidity = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Relative humidity percentage",
    )
    power_consumption_kw = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        validators=[MinValueValidator(0)],
        help_text="Current power draw in kW",
    )
    compressor_status = models.BooleanField(
        default=False,
        help_text="Whether the compressor is currently running",
    )
    setpoint_temp = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        help_text="Target temperature in °C",
    )
    fan_speed = models.PositiveIntegerField(
        default=0,
        help_text="Fan speed level (0=off, 1=low, 2=med, 3=high)",
    )
    raw_payload = models.JSONField(
        default=dict,
        blank=True,
        help_text="Original MQTT payload for debugging",
    )

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["device", "-timestamp"]),
            models.Index(fields=["-timestamp"]),
        ]
        verbose_name = "Sensor Reading"
        verbose_name_plural = "Sensor Readings"

    def __str__(self):
        return (
            f"{self.device.device_id} @ {self.timestamp:%Y-%m-%d %H:%M} — "
            f"{self.indoor_temp}°C / {self.power_consumption_kw}kW"
        )


class EnergyEvaluation(models.Model):
    """
    Performance evaluation of an algorithm on a specific device over a time period.

    Computes industry-standard metrics: COP, EER, SEER, and a letter grade.
    """

    GRADE_CHOICES = [
        ("A+", "A+ — Exceptional"),
        ("A", "A — Excellent"),
        ("B", "B — Good"),
        ("C", "C — Average"),
        ("D", "D — Below Average"),
        ("F", "F — Poor"),
    ]

    algorithm = models.ForeignKey(
        ACAlgorithmVersion,
        on_delete=models.CASCADE,
        related_name="evaluations",
    )
    device = models.ForeignKey(
        HVACDevice,
        on_delete=models.CASCADE,
        related_name="evaluations",
    )
    evaluation_period_start = models.DateTimeField(
        help_text="Start of the evaluation window",
    )
    evaluation_period_end = models.DateTimeField(
        help_text="End of the evaluation window",
    )
    cop = models.DecimalField(
        max_digits=6,
        decimal_places=3,
        help_text="Coefficient of Performance (cooling output / energy input)",
    )
    eer = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        help_text="Energy Efficiency Ratio (BTU/h per watt)",
    )
    seer = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        help_text="Seasonal Energy Efficiency Ratio",
    )
    total_energy_kwh = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        help_text="Total energy consumed in kWh over the evaluation period",
    )
    avg_comfort_deviation = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        help_text="Average deviation from setpoint temperature in °C",
    )
    runtime_hours = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        help_text="Total compressor runtime in hours",
    )
    efficiency_grade = models.CharField(
        max_length=2,
        choices=GRADE_CHOICES,
        help_text="Overall efficiency letter grade",
    )
    notes = models.TextField(
        blank=True,
        help_text="Additional evaluation notes or recommendations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Energy Evaluation"
        verbose_name_plural = "Energy Evaluations"

    def __str__(self):
        return (
            f"[{self.efficiency_grade}] {self.algorithm.name} on "
            f"{self.device.name} — COP: {self.cop}"
        )
