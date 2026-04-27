"""
Django management command to start the MQTT listener.

Subscribes to HVAC sensor topics and persists readings in real-time.

Usage:
    python manage.py start_mqtt_listener
    python manage.py start_mqtt_listener --broker mqtt.example.com --port 1883
"""

import signal
import sys
import logging

from django.core.management.base import BaseCommand

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Start the MQTT listener for real-time HVAC sensor data ingestion."

    def add_arguments(self, parser):
        parser.add_argument(
            "--broker",
            type=str,
            default=None,
            help="MQTT broker hostname (overrides settings.MQTT_BROKER_HOST)",
        )
        parser.add_argument(
            "--port",
            type=int,
            default=None,
            help="MQTT broker port (overrides settings.MQTT_BROKER_PORT)",
        )
        parser.add_argument(
            "--client-id",
            type=str,
            default=None,
            help="MQTT client ID (overrides settings.MQTT_CLIENT_ID)",
        )

    def handle(self, *args, **options):
        from hvac_app.services.mqtt_client import HVACMqttClient

        self.stdout.write(self.style.SUCCESS("Starting MQTT listener…"))

        client = HVACMqttClient(
            broker_host=options.get("broker"),
            broker_port=options.get("port"),
            client_id=options.get("client_id"),
        )

        # Graceful shutdown on SIGINT / SIGTERM
        def shutdown(signum, frame):
            self.stdout.write(self.style.WARNING("\nShutting down MQTT listener…"))
            client.disconnect()
            sys.exit(0)

        signal.signal(signal.SIGINT, shutdown)
        signal.signal(signal.SIGTERM, shutdown)

        try:
            client.connect()
            self.stdout.write(self.style.SUCCESS(
                "MQTT listener running. Press Ctrl+C to stop."
            ))
            client.loop_forever()
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"MQTT listener failed: {exc}"))
            sys.exit(1)
