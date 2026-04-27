"""
MongoDB client service for retrieving historical HVAC data from AWS.

Connects to MongoDB Atlas / AWS DocumentDB to pull historical sensor
readings and device metadata, and syncs them into the Django database.
"""

import logging
from datetime import datetime, timezone
from decimal import Decimal

from django.conf import settings

logger = logging.getLogger(__name__)


class MongoDBClient:
    """
    Client for AWS-hosted MongoDB with connection pooling.

    Usage:
        client = MongoDBClient()
        readings = client.get_historical_readings("device-001", days=30)
        client.sync_historical_data()
        client.close()
    """

    def __init__(self, uri: str | None = None, db_name: str | None = None):
        self.uri = uri or settings.MONGODB_URI
        self.db_name = db_name or settings.MONGODB_DB_NAME
        self._client = None
        self._db = None

    @property
    def client(self):
        """Lazy-initialise the pymongo client."""
        if self._client is None:
            try:
                from pymongo import MongoClient
                self._client = MongoClient(
                    self.uri,
                    serverSelectionTimeoutMS=5000,
                    connectTimeoutMS=5000,
                    maxPoolSize=10,
                )
                # Test connection
                self._client.admin.command("ping")
                logger.info("Connected to MongoDB at %s", self.uri)
            except Exception as exc:
                logger.error("MongoDB connection failed: %s", exc)
                raise
        return self._client

    @property
    def db(self):
        """Return the configured database."""
        if self._db is None:
            self._db = self.client[self.db_name]
        return self._db

    def close(self):
        """Close the MongoDB connection."""
        if self._client:
            self._client.close()
            self._client = None
            self._db = None
            logger.info("MongoDB connection closed.")

    # ── Query methods ─────────────────────────────────────────────────────

    def get_historical_readings(
        self,
        device_id: str,
        days: int = 30,
        limit: int = 10000,
    ) -> list[dict]:
        """
        Retrieve historical sensor readings for a device.

        Args:
            device_id: MQTT device identifier.
            days: Number of days to look back.
            limit: Maximum number of documents.

        Returns:
            List of reading dictionaries.
        """
        from datetime import timedelta

        collection_name = settings.MONGODB_COLLECTION_READINGS
        collection = self.db[collection_name]

        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        cursor = (
            collection
            .find(
                {
                    "device_id": device_id,
                    "timestamp": {"$gte": cutoff},
                },
                {"_id": 0},
            )
            .sort("timestamp", -1)
            .limit(limit)
        )

        readings = list(cursor)
        logger.info(
            "Retrieved %d historical readings for %s (last %d days)",
            len(readings), device_id, days,
        )
        return readings

    def get_device_metadata(self, device_id: str | None = None) -> list[dict]:
        """
        Retrieve device metadata from MongoDB.

        Args:
            device_id: Optional filter for a specific device.

        Returns:
            List of device metadata dictionaries.
        """
        collection_name = settings.MONGODB_COLLECTION_DEVICES
        collection = self.db[collection_name]

        query = {}
        if device_id:
            query["device_id"] = device_id

        devices = list(collection.find(query, {"_id": 0}))
        logger.info("Retrieved %d device metadata records.", len(devices))
        return devices

    def sync_historical_data(self, device_id: str | None = None, days: int = 7):
        """
        Pull historical readings from MongoDB and create SensorReading
        records in Django's PostgreSQL database.

        Skips readings that already exist (by device + timestamp).

        Args:
            device_id: Optional filter for a specific device.
            days: Number of days to sync.

        Returns:
            Number of new readings created.
        """
        from hvac_app.models import HVACDevice, SensorReading

        # Determine which devices to sync
        if device_id:
            devices = self.get_device_metadata(device_id)
        else:
            devices = self.get_device_metadata()

        total_created = 0

        for dev_meta in devices:
            did = dev_meta.get("device_id")
            if not did:
                continue

            # Ensure device exists in Django
            device, _ = HVACDevice.objects.get_or_create(
                device_id=did,
                defaults={
                    "name": dev_meta.get("name", f"Synced {did}"),
                    "location": dev_meta.get("location", ""),
                    "capacity_kw": Decimal(
                        str(dev_meta.get("capacity_kw", 3.5))
                    ),
                    "device_type": dev_meta.get("device_type", "split"),
                },
            )

            # Pull readings
            readings = self.get_historical_readings(did, days=days)
            batch = []

            for r in readings:
                ts = r.get("timestamp")
                if isinstance(ts, str):
                    try:
                        ts = datetime.fromisoformat(ts)
                    except ValueError:
                        continue
                if ts and ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)

                # Skip duplicates
                if SensorReading.objects.filter(
                    device=device, timestamp=ts,
                ).exists():
                    continue

                batch.append(
                    SensorReading(
                        device=device,
                        timestamp=ts,
                        indoor_temp=Decimal(str(r.get("indoor_temp", 0))),
                        outdoor_temp=Decimal(str(r.get("outdoor_temp", 0))),
                        humidity=Decimal(str(r.get("humidity", 0))),
                        power_consumption_kw=Decimal(
                            str(r.get("power_consumption_kw", 0))
                        ),
                        compressor_status=bool(r.get("compressor_status")),
                        setpoint_temp=Decimal(str(r.get("setpoint_temp", 24))),
                        fan_speed=int(r.get("fan_speed", 0)),
                        raw_payload=r,
                    )
                )

            if batch:
                SensorReading.objects.bulk_create(batch, batch_size=500)
                total_created += len(batch)
                logger.info(
                    "Synced %d readings for device %s", len(batch), did,
                )

        logger.info("Total readings synced from MongoDB: %d", total_created)
        return total_created
