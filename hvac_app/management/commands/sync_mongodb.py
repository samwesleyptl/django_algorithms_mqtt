"""
Django management command to sync historical data from MongoDB.

Usage:
    python manage.py sync_mongodb
    python manage.py sync_mongodb --device device-001 --days 30
"""

import logging

from django.core.management.base import BaseCommand

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Sync historical HVAC data from AWS MongoDB into PostgreSQL."

    def add_arguments(self, parser):
        parser.add_argument(
            "--device",
            type=str,
            default=None,
            help="Sync only a specific device_id",
        )
        parser.add_argument(
            "--days",
            type=int,
            default=7,
            help="Number of days of history to sync (default: 7)",
        )

    def handle(self, *args, **options):
        from hvac_app.services.mongodb_client import MongoDBClient

        device_id = options.get("device")
        days = options["days"]

        self.stdout.write(
            f"Syncing MongoDB data (device={device_id or 'all'}, days={days})…"
        )

        client = MongoDBClient()
        try:
            count = client.sync_historical_data(
                device_id=device_id, days=days,
            )
            self.stdout.write(
                self.style.SUCCESS(f"Synced {count} readings from MongoDB.")
            )
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"Sync failed: {exc}"))
        finally:
            client.close()
