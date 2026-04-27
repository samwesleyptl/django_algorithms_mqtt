"""
Celery tasks for asynchronous HVAC operations.

Tasks:
    run_evaluation       — Async algorithm performance evaluation
    sync_mongodb_data    — Periodic MongoDB sync
    cleanup_old_readings — Periodic stale data cleanup
"""

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="hvac_app.tasks.run_evaluation",
    max_retries=2,
    default_retry_delay=10,
    acks_late=True,
)
def run_evaluation(
    self,
    algorithm_id: int,
    device_id: int,
    period_start_iso: str,
    period_end_iso: str,
) -> dict:
    """
    Async Celery task to evaluate an algorithm's performance.

    Args:
        algorithm_id: PK of the ACAlgorithmVersion.
        device_id: PK of the HVACDevice.
        period_start_iso: ISO-8601 start datetime.
        period_end_iso: ISO-8601 end datetime.

    Returns:
        dict with evaluation results.
    """
    from datetime import datetime, timezone as tz
    from hvac_app.services.energy_calculator import EnergyEfficiencyCalculator

    self.update_state(state="PROGRESS", meta={"step": "initializing"})

    period_start = datetime.fromisoformat(period_start_iso)
    period_end = datetime.fromisoformat(period_end_iso)

    calculator = EnergyEfficiencyCalculator()

    try:
        self.update_state(state="PROGRESS", meta={"step": "computing"})
        result = calculator.evaluate_algorithm(
            algorithm_id=algorithm_id,
            device_id=device_id,
            period_start=period_start,
            period_end=period_end,
        )
        logger.info(
            "Evaluation task complete: algorithm=%d device=%d grade=%s",
            algorithm_id, device_id, result["grade"],
        )
        return result
    except ValueError as exc:
        logger.error("Evaluation failed: %s", exc)
        raise self.retry(exc=exc)


@shared_task(
    name="hvac_app.tasks.sync_mongodb_data",
    acks_late=True,
)
def sync_mongodb_data(device_id: str | None = None, days: int = 1) -> dict:
    """
    Periodic task to sync recent MongoDB data into PostgreSQL.

    Designed to run as a Celery Beat scheduled task (e.g., every hour).
    """
    from hvac_app.services.mongodb_client import MongoDBClient

    logger.info("Starting MongoDB sync (device=%s, days=%d)", device_id, days)

    client = MongoDBClient()
    try:
        count = client.sync_historical_data(device_id=device_id, days=days)
        logger.info("MongoDB sync complete: %d readings synced.", count)
        return {"status": "success", "readings_synced": count}
    except Exception as exc:
        logger.error("MongoDB sync failed: %s", exc)
        return {"status": "failed", "error": str(exc)}
    finally:
        client.close()


@shared_task(
    name="hvac_app.tasks.cleanup_old_readings",
    acks_late=True,
)
def cleanup_old_readings(days: int = 90) -> dict:
    """
    Periodic task to delete sensor readings older than N days.

    Keeps the database size manageable for high-frequency MQTT data.
    """
    from hvac_app.models import SensorReading

    cutoff = timezone.now() - timedelta(days=days)
    count, _ = SensorReading.objects.filter(timestamp__lt=cutoff).delete()

    logger.info("Cleaned up %d sensor readings older than %d days.", count, days)
    return {"status": "success", "deleted_count": count, "cutoff_days": days}
