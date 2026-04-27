"""
Energy efficiency calculator service.

Computes industry-standard HVAC performance metrics:
    COP  — Coefficient of Performance
    EER  — Energy Efficiency Ratio
    SEER — Seasonal Energy Efficiency Ratio

Also provides algorithm comparison and savings estimation.
"""

import logging
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

import numpy as np

logger = logging.getLogger(__name__)

# ─── Efficiency grade thresholds (based on COP) ──────────────────────────────
GRADE_THRESHOLDS = [
    (Decimal("5.0"), "A+"),
    (Decimal("4.0"), "A"),
    (Decimal("3.0"), "B"),
    (Decimal("2.5"), "C"),
    (Decimal("2.0"), "D"),
]

# BTU per kWh conversion factor
BTU_PER_KWH = Decimal("3412.14")


class EnergyEfficiencyCalculator:
    """
    Computes HVAC energy efficiency metrics from sensor readings.

    Usage:
        calc = EnergyEfficiencyCalculator()
        result = calc.evaluate_algorithm(algorithm_id, device_id, start, end)
        comparison = calc.compare_algorithms([alg1_id, alg2_id], device_id, start, end)
    """

    def calculate_cop(
        self,
        cooling_output_kwh: Decimal,
        energy_input_kwh: Decimal,
    ) -> Decimal:
        """
        Coefficient of Performance = cooling output / energy input.

        A COP of 3.0 means 3 kWh of cooling per 1 kWh of electricity.
        """
        if energy_input_kwh <= 0:
            return Decimal("0")
        cop = cooling_output_kwh / energy_input_kwh
        return cop.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    def calculate_eer(self, cop: Decimal) -> Decimal:
        """
        Energy Efficiency Ratio = COP × 3.412 (converts to BTU/Wh).
        """
        eer = cop * BTU_PER_KWH / Decimal("1000")
        return eer.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    def calculate_seer(
        self,
        total_cooling_btu: Decimal,
        total_energy_wh: Decimal,
    ) -> Decimal:
        """
        Seasonal Energy Efficiency Ratio = total cooling BTU / total Wh
        over a full season.
        """
        if total_energy_wh <= 0:
            return Decimal("0")
        seer = total_cooling_btu / total_energy_wh
        return seer.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    def determine_grade(self, cop: Decimal) -> str:
        """Map COP to an efficiency letter grade."""
        for threshold, grade in GRADE_THRESHOLDS:
            if cop >= threshold:
                return grade
        return "F"

    def evaluate_algorithm(
        self,
        algorithm_id: int,
        device_id: int,
        period_start: datetime,
        period_end: datetime,
    ) -> dict:
        """
        Full evaluation pipeline for an algorithm on a device.

        Queries SensorReading data, computes COP/EER/SEER, comfort deviation,
        runtime hours, and creates an EnergyEvaluation record.

        Returns:
            dict with all computed metrics and the saved evaluation ID.
        """
        from hvac_app.models import (
            ACAlgorithmVersion,
            HVACDevice,
            SensorReading,
            EnergyEvaluation,
        )

        algorithm = ACAlgorithmVersion.objects.get(pk=algorithm_id)
        device = HVACDevice.objects.get(pk=device_id)

        # Fetch readings in the evaluation window
        readings = SensorReading.objects.filter(
            device=device,
            timestamp__gte=period_start,
            timestamp__lte=period_end,
        ).order_by("timestamp")

        if not readings.exists():
            raise ValueError(
                f"No sensor readings for device {device.device_id} "
                f"between {period_start} and {period_end}"
            )

        # ── Aggregate metrics ─────────────────────────────────────────────
        power_values = []
        comfort_deviations = []
        compressor_on_count = 0
        total_readings = 0

        for r in readings.iterator():
            total_readings += 1
            power_values.append(float(r.power_consumption_kw))
            deviation = abs(float(r.indoor_temp) - float(r.setpoint_temp))
            comfort_deviations.append(deviation)
            if r.compressor_status:
                compressor_on_count += 1

        power_arr = np.array(power_values)

        # Time span in hours
        duration = period_end - period_start
        duration_hours = Decimal(str(duration.total_seconds() / 3600))

        # Total energy consumed (trapezoidal approximation in kWh)
        if total_readings > 1:
            interval_hours = float(duration_hours) / (total_readings - 1)
            total_energy_kwh = Decimal(
                str(np.trapezoid(power_arr, dx=interval_hours))
            )
        else:
            total_energy_kwh = Decimal(str(power_arr[0])) * duration_hours

        total_energy_kwh = total_energy_kwh.quantize(
            Decimal("0.001"), rounding=ROUND_HALF_UP,
        )

        # Cooling output estimation (capacity × duty cycle)
        duty_cycle = Decimal(str(compressor_on_count / total_readings))
        cooling_output_kwh = (
            device.capacity_kw * duty_cycle * duration_hours
        ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

        # Runtime hours
        runtime_hours = (duty_cycle * duration_hours).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP,
        )

        # Comfort deviation
        avg_comfort_deviation = Decimal(
            str(np.mean(comfort_deviations))
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # ── Compute efficiency metrics ────────────────────────────────────
        cop = self.calculate_cop(cooling_output_kwh, total_energy_kwh)
        eer = self.calculate_eer(cop)

        # SEER (BTU-based)
        total_cooling_btu = cooling_output_kwh * BTU_PER_KWH
        total_energy_wh = total_energy_kwh * Decimal("1000")
        seer = self.calculate_seer(total_cooling_btu, total_energy_wh)

        grade = self.determine_grade(cop)

        # ── Persist evaluation ────────────────────────────────────────────
        evaluation = EnergyEvaluation.objects.create(
            algorithm=algorithm,
            device=device,
            evaluation_period_start=period_start,
            evaluation_period_end=period_end,
            cop=cop,
            eer=eer,
            seer=seer,
            total_energy_kwh=total_energy_kwh,
            avg_comfort_deviation=avg_comfort_deviation,
            runtime_hours=runtime_hours,
            efficiency_grade=grade,
            notes=(
                f"Evaluated over {duration_hours}h with {total_readings} readings. "
                f"Duty cycle: {duty_cycle:.1%}."
            ),
        )

        result = {
            "evaluation_id": evaluation.pk,
            "algorithm": str(algorithm),
            "device": str(device.name),
            "period": {
                "start": period_start.isoformat(),
                "end": period_end.isoformat(),
                "duration_hours": float(duration_hours),
            },
            "metrics": {
                "cop": float(cop),
                "eer": float(eer),
                "seer": float(seer),
                "total_energy_kwh": float(total_energy_kwh),
                "cooling_output_kwh": float(cooling_output_kwh),
                "avg_comfort_deviation_c": float(avg_comfort_deviation),
                "runtime_hours": float(runtime_hours),
                "duty_cycle": float(duty_cycle),
            },
            "grade": grade,
            "total_readings": total_readings,
        }

        logger.info(
            "Evaluation complete: %s on %s → Grade %s (COP=%.3f)",
            algorithm.name, device.name, grade, cop,
        )
        return result

    def compare_algorithms(
        self,
        algorithm_ids: list[int],
        device_id: int,
        period_start: datetime,
        period_end: datetime,
    ) -> dict:
        """
        Side-by-side comparison of multiple algorithms on the same device.

        Returns ranked results with relative efficiency differences.
        """
        results = []
        for alg_id in algorithm_ids:
            try:
                result = self.evaluate_algorithm(
                    alg_id, device_id, period_start, period_end,
                )
                results.append(result)
            except (ValueError, Exception) as exc:
                logger.warning("Skipping algorithm %d: %s", alg_id, exc)
                results.append({
                    "algorithm_id": alg_id,
                    "error": str(exc),
                })

        # Sort valid results by COP (descending)
        valid = [r for r in results if "metrics" in r]
        valid.sort(key=lambda r: r["metrics"]["cop"], reverse=True)

        # Compute relative savings vs worst performer
        if len(valid) >= 2:
            worst_energy = valid[-1]["metrics"]["total_energy_kwh"]
            for r in valid:
                savings_kwh = worst_energy - r["metrics"]["total_energy_kwh"]
                r["savings_vs_worst_kwh"] = round(savings_kwh, 3)
                if worst_energy > 0:
                    r["savings_vs_worst_pct"] = round(
                        (savings_kwh / worst_energy) * 100, 1,
                    )

        return {
            "device_id": device_id,
            "period": {
                "start": period_start.isoformat(),
                "end": period_end.isoformat(),
            },
            "rankings": valid,
            "errors": [r for r in results if "error" in r],
        }

    def calculate_savings_potential(
        self,
        device_id: int,
        current_cop: Decimal,
        target_cop: Decimal,
        monthly_energy_kwh: Decimal,
        cost_per_kwh: Decimal = Decimal("0.12"),
    ) -> dict:
        """
        Estimate potential energy and cost savings from upgrading efficiency.

        Args:
            device_id: Device being analyzed.
            current_cop: Current operating COP.
            target_cop: Target COP after algorithm upgrade.
            monthly_energy_kwh: Current monthly energy consumption.
            cost_per_kwh: Electricity cost per kWh.

        Returns:
            dict with monthly/annual savings estimates.
        """
        if current_cop <= 0 or target_cop <= 0:
            raise ValueError("COP values must be positive.")

        # Same cooling output, different efficiency
        cooling_output = monthly_energy_kwh * current_cop
        new_energy = cooling_output / target_cop

        monthly_savings_kwh = (monthly_energy_kwh - new_energy).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP,
        )
        monthly_savings_cost = (monthly_savings_kwh * cost_per_kwh).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP,
        )

        return {
            "device_id": device_id,
            "current_cop": float(current_cop),
            "target_cop": float(target_cop),
            "monthly": {
                "current_energy_kwh": float(monthly_energy_kwh),
                "projected_energy_kwh": float(new_energy.quantize(Decimal("0.01"))),
                "savings_kwh": float(monthly_savings_kwh),
                "savings_cost": float(monthly_savings_cost),
            },
            "annual": {
                "savings_kwh": float((monthly_savings_kwh * 12).quantize(Decimal("0.01"))),
                "savings_cost": float((monthly_savings_cost * 12).quantize(Decimal("0.01"))),
            },
            "efficiency_improvement_pct": float(
                ((target_cop - current_cop) / current_cop * 100).quantize(Decimal("0.1"))
            ),
        }
