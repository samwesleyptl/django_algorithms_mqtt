"""
Tests for the energy efficiency calculator service.
"""

import pytest
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone

from hvac_app.services.energy_calculator import EnergyEfficiencyCalculator


class TestEnergyCalculatorMethods:
    """Unit tests for calculator methods (no DB required)."""

    def setup_method(self):
        self.calc = EnergyEfficiencyCalculator()

    def test_calculate_cop(self):
        cop = self.calc.calculate_cop(
            cooling_output_kwh=Decimal("15.0"),
            energy_input_kwh=Decimal("5.0"),
        )
        assert cop == Decimal("3.000")

    def test_calculate_cop_zero_input(self):
        cop = self.calc.calculate_cop(
            cooling_output_kwh=Decimal("10.0"),
            energy_input_kwh=Decimal("0"),
        )
        assert cop == Decimal("0")

    def test_calculate_eer(self):
        eer = self.calc.calculate_eer(Decimal("3.0"))
        # EER = COP × 3412.14 / 1000 = 3.0 × 3.41214 ≈ 10.236
        assert float(eer) == pytest.approx(10.236, abs=0.01)

    def test_calculate_seer(self):
        seer = self.calc.calculate_seer(
            total_cooling_btu=Decimal("50000"),
            total_energy_wh=Decimal("4000"),
        )
        assert seer == Decimal("12.500")

    def test_determine_grade_a_plus(self):
        assert self.calc.determine_grade(Decimal("5.5")) == "A+"

    def test_determine_grade_a(self):
        assert self.calc.determine_grade(Decimal("4.2")) == "A"

    def test_determine_grade_b(self):
        assert self.calc.determine_grade(Decimal("3.5")) == "B"

    def test_determine_grade_c(self):
        assert self.calc.determine_grade(Decimal("2.7")) == "C"

    def test_determine_grade_d(self):
        assert self.calc.determine_grade(Decimal("2.1")) == "D"

    def test_determine_grade_f(self):
        assert self.calc.determine_grade(Decimal("1.5")) == "F"


@pytest.mark.django_db
class TestEvaluateAlgorithm:
    """Integration tests requiring database."""

    def test_evaluate_algorithm(self, algorithm, device, sensor_readings):
        calc = EnergyEfficiencyCalculator()
        now = timezone.now()

        result = calc.evaluate_algorithm(
            algorithm_id=algorithm.pk,
            device_id=device.pk,
            period_start=now - timedelta(hours=24),
            period_end=now,
        )

        assert "evaluation_id" in result
        assert "metrics" in result
        assert "grade" in result
        assert result["metrics"]["cop"] > 0
        assert result["metrics"]["eer"] > 0
        assert result["total_readings"] > 0

    def test_evaluate_no_readings(self, algorithm, device):
        calc = EnergyEfficiencyCalculator()
        now = timezone.now()

        with pytest.raises(ValueError, match="No sensor readings"):
            calc.evaluate_algorithm(
                algorithm_id=algorithm.pk,
                device_id=device.pk,
                period_start=now - timedelta(days=365),
                period_end=now - timedelta(days=364),
            )

    def test_savings_potential(self, device):
        calc = EnergyEfficiencyCalculator()

        result = calc.calculate_savings_potential(
            device_id=device.pk,
            current_cop=Decimal("2.5"),
            target_cop=Decimal("4.0"),
            monthly_energy_kwh=Decimal("500"),
            cost_per_kwh=Decimal("0.12"),
        )

        assert result["monthly"]["savings_kwh"] > 0
        assert result["annual"]["savings_cost"] > 0
        assert result["efficiency_improvement_pct"] == 60.0
