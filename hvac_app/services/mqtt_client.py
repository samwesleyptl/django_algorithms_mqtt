"""
MQTT client service for real-time HVAC sensor data ingestion.

Subscribes to MQTT topics published by HVAC devices, parses JSON payloads,
and persists SensorReading records into the Django database.

Topics:
    hvac/<device_id>/sensors  — periodic sensor telemetry
    hvac/<device_id>/status   — device online/offline events
"""

import json
import logging
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import paho.mqtt.client as mqtt
from django.conf import settings
from django.utils import timezone as dj_timezone

logger = logging.getLogger(__name__)

# Maximum reconnection backoff in seconds
MAX_BACKOFF = 60


class HVACMqttClient:
    """
    Managed MQTT client that ingests HVAC telemetry into Django models.

    Usage:
        client = HVACMqttClient()
        client.connect()
        client.loop_forever()   # blocks — run in management command
    """

    def __init__(
        self,
        broker_host: str | None = None,
        broker_port: int | None = None,
        client_id: str | None = None,
    ):
        self.broker_host = broker_host or settings.MQTT_BROKER_HOST
        self.broker_port = broker_port or settings.MQTT_BROKER_PORT
        self.client_id = client_id or settings.MQTT_CLIENT_ID
        self._backoff = 1

        self.client = mqtt.Client(
            client_id=self.client_id,
            clean_session=True,
            protocol=mqtt.MQTTv311,
        )

        # Optional auth
        username = settings.MQTT_USERNAME
        password = settings.MQTT_PASSWORD
        if username:
            self.client.username_pw_set(username, password)

        # Callbacks
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    # ── Connection lifecycle ──────────────────────────────────────────────

    def connect(self):
        """Connect to the MQTT broker."""
        logger.info(
            "Connecting to MQTT broker %s:%s as '%s'",
            self.broker_host, self.broker_port, self.client_id,
        )
        self.client.connect(self.broker_host, self.broker_port, keepalive=60)

    def loop_forever(self):
        """Blocking event loop with automatic reconnection."""
        self.client.loop_forever(retry_first_connection=True)

    def disconnect(self):
        """Gracefully disconnect."""
        self.client.disconnect()
        logger.info("Disconnected from MQTT broker.")

    # ── Callbacks ─────────────────────────────────────────────────────────

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            logger.info("Connected to MQTT broker successfully.")
            self._backoff = 1  # reset backoff on successful connect
            # Subscribe to configured topics
            topics = [
                (settings.MQTT_TOPIC_SENSORS, 1),
                (settings.MQTT_TOPIC_STATUS, 1),
            ]
            client.subscribe(topics)
            logger.info("Subscribed to topics: %s", [t[0] for t in topics])
        else:
            logger.error("MQTT connection failed with code %d", rc)

    def _on_disconnect(self, client, userdata, rc):
        if rc != 0:
            logger.warning(
                "Unexpected MQTT disconnect (rc=%d). Reconnecting in %ds…",
                rc, self._backoff,
            )
            time.sleep(self._backoff)
            self._backoff = min(self._backoff * 2, MAX_BACKOFF)
        else:
            logger.info("MQTT disconnected cleanly.")

    def _on_message(self, client, userdata, msg):
        """Route incoming messages to the appropriate handler."""
        topic = msg.topic
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.error("Bad MQTT payload on %s: %s", topic, exc)
            return

        # Route by topic pattern
        parts = topic.split("/")
        if len(parts) < 3:
            logger.warning("Unexpected topic format: %s", topic)
            return

        device_id = parts[1]
        msg_type = parts[2]

        if msg_type == "sensors":
            self._handle_sensor_reading(device_id, payload)
        elif msg_type == "status":
            self._handle_status_update(device_id, payload)
        else:
            logger.debug("Ignoring unknown message type: %s", msg_type)

    # ── Message handlers ──────────────────────────────────────────────────

    def _handle_sensor_reading(self, device_id: str, payload: dict):
        """Parse sensor payload and create a SensorReading record."""
        from hvac_app.models import HVACDevice, SensorReading

        # Auto-register unknown devices
        device, created = HVACDevice.objects.get_or_create(
            device_id=device_id,
            defaults={
                "name": f"Auto-registered {device_id}",
                "capacity_kw": Decimal("3.5"),
                "device_type": "split",
                "is_online": True,
            },
        )
        if created:
            logger.info("Auto-registered new device: %s", device_id)

        # Update last seen
        now = dj_timezone.now()
        HVACDevice.objects.filter(pk=device.pk).update(
            is_online=True, last_seen=now,
        )

        # Parse fields with safe defaults
        try:
            reading = SensorReading(
                device=device,
                timestamp=self._parse_timestamp(payload.get("timestamp"), now),
                indoor_temp=Decimal(str(payload.get("indoor_temp", 0))),
                outdoor_temp=Decimal(str(payload.get("outdoor_temp", 0))),
                humidity=Decimal(str(payload.get("humidity", 0))),
                power_consumption_kw=Decimal(
                    str(payload.get("power_consumption_kw", 0))
                ),
                compressor_status=bool(payload.get("compressor_status", False)),
                setpoint_temp=Decimal(str(payload.get("setpoint_temp", 24))),
                fan_speed=int(payload.get("fan_speed", 0)),
                raw_payload=payload,
            )
            reading.save()
            logger.debug("Saved sensor reading for %s", device_id)
        except (InvalidOperation, ValueError, TypeError) as exc:
            logger.error(
                "Failed to save sensor reading for %s: %s — payload: %s",
                device_id, exc, payload,
            )

    def _handle_status_update(self, device_id: str, payload: dict):
        """Handle device online/offline status messages."""
        from hvac_app.models import HVACDevice

        status = payload.get("status", "").lower()
        is_online = status in ("online", "connected", "1", "true")

        updated = HVACDevice.objects.filter(device_id=device_id).update(
            is_online=is_online,
            last_seen=dj_timezone.now() if is_online else None,
        )
        if updated:
            logger.info("Device %s status → %s", device_id, status)
        else:
            logger.warning("Status update for unknown device: %s", device_id)

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _parse_timestamp(raw, default):
        """Parse an ISO timestamp string, falling back to default."""
        if not raw:
            return default
        try:
            dt = datetime.fromisoformat(str(raw))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except (ValueError, TypeError):
            return default
