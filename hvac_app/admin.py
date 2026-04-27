"""
Django admin configuration for HVAC models.
"""

from django.contrib import admin
from .models import ACAlgorithmVersion, HVACDevice, SensorReading, EnergyEvaluation


@admin.register(ACAlgorithmVersion)
class ACAlgorithmVersionAdmin(admin.ModelAdmin):
    list_display = ["name", "version", "is_active", "created_at", "updated_at"]
    list_filter = ["is_active", "created_at"]
    search_fields = ["name", "version", "description"]
    readonly_fields = ["created_at", "updated_at"]
    list_editable = ["is_active"]


@admin.register(HVACDevice)
class HVACDeviceAdmin(admin.ModelAdmin):
    list_display = [
        "name", "device_id", "device_type", "capacity_kw",
        "algorithm", "is_online", "last_seen",
    ]
    list_filter = ["device_type", "is_online", "algorithm"]
    search_fields = ["name", "device_id", "location"]
    readonly_fields = ["created_at", "updated_at", "last_seen"]


@admin.register(SensorReading)
class SensorReadingAdmin(admin.ModelAdmin):
    list_display = [
        "device", "timestamp", "indoor_temp", "outdoor_temp",
        "humidity", "power_consumption_kw", "compressor_status",
    ]
    list_filter = ["device", "compressor_status", "timestamp"]
    readonly_fields = ["raw_payload"]
    date_hierarchy = "timestamp"


@admin.register(EnergyEvaluation)
class EnergyEvaluationAdmin(admin.ModelAdmin):
    list_display = [
        "algorithm", "device", "efficiency_grade", "cop",
        "eer", "seer", "total_energy_kwh", "created_at",
    ]
    list_filter = ["efficiency_grade", "algorithm", "device"]
    readonly_fields = ["created_at"]
