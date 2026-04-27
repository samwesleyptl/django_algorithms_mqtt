"""
Tests for REST API endpoints.
"""

import pytest
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestAlgorithmAPI:
    def test_list_algorithms(self, api_client, algorithm):
        resp = api_client.get("/api/v1/algorithms/")
        assert resp.status_code == 200
        assert len(resp.json()) >= 1

    def test_create_algorithm(self, api_client):
        resp = api_client.post("/api/v1/algorithms/", {
            "name": "Test Algorithm",
            "version": "1.0.0",
            "description": "A test algorithm",
            "parameters": {"key": "value"},
        }, format="json")
        assert resp.status_code == 201
        assert resp.json()["name"] == "Test Algorithm"

    def test_get_algorithm_detail(self, api_client, algorithm):
        resp = api_client.get(f"/api/v1/algorithms/{algorithm.pk}/")
        assert resp.status_code == 200
        assert resp.json()["name"] == algorithm.name

    def test_update_algorithm(self, api_client, algorithm):
        resp = api_client.put(
            f"/api/v1/algorithms/{algorithm.pk}/",
            {"description": "Updated description"},
            format="json",
        )
        assert resp.status_code == 200
        assert resp.json()["description"] == "Updated description"

    def test_delete_algorithm(self, api_client, algorithm):
        resp = api_client.delete(f"/api/v1/algorithms/{algorithm.pk}/")
        assert resp.status_code == 204

    def test_activate_algorithm(self, api_client, algorithm):
        resp = api_client.post(f"/api/v1/algorithms/{algorithm.pk}/activate/")
        assert resp.status_code == 200
        assert resp.json()["algorithm"]["is_active"] is True

    def test_404_algorithm(self, api_client):
        resp = api_client.get("/api/v1/algorithms/99999/")
        assert resp.status_code == 404


@pytest.mark.django_db
class TestDeviceAPI:
    def test_list_devices(self, api_client, device):
        resp = api_client.get("/api/v1/devices/")
        assert resp.status_code == 200
        assert len(resp.json()) >= 1

    def test_create_device(self, api_client):
        resp = api_client.post("/api/v1/devices/", {
            "device_id": "new-device-001",
            "name": "New Test Device",
            "capacity_kw": "3.5",
            "device_type": "split",
        }, format="json")
        assert resp.status_code == 201

    def test_get_device_readings(self, api_client, device, sensor_readings):
        resp = api_client.get(f"/api/v1/devices/{device.pk}/readings/")
        assert resp.status_code == 200
        assert resp.json()["count"] > 0


@pytest.mark.django_db
class TestDashboardStatsAPI:
    def test_dashboard_stats(self, api_client, device, algorithm):
        resp = api_client.get("/api/v1/dashboard/stats/")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_devices" in data
        assert "online_devices" in data
        assert "total_algorithms" in data


@pytest.mark.django_db
class TestCalculatorAPI:
    def test_calculator(self, api_client, device):
        resp = api_client.post("/api/v1/calculator/", {
            "device_id": device.pk,
            "current_cop": "2.5",
            "target_cop": "4.0",
            "monthly_energy_kwh": "500",
            "cost_per_kwh": "0.12",
        }, format="json")
        assert resp.status_code == 200
        data = resp.json()
        assert data["monthly"]["savings_kwh"] > 0
