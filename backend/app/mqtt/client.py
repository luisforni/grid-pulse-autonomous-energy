"""
MQTT v5 async client — bridges IoT agent telemetry to the GridPulse backend.

Topics (QoS 1):
  gridpulse/{substation_id}/telemetry      ← agent readings
  gridpulse/{substation_id}/bids           ← bid submissions
  gridpulse/{substation_id}/signals        → incentive broadcasts
  gridpulse/{substation_id}/auctions       → auction results
"""

import asyncio
import json
from collections.abc import Callable, Coroutine
from typing import Any

import aiomqtt

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

MessageHandler = Callable[[str, dict[str, Any]], Coroutine[Any, Any, None]]


class MQTTClient:
    def __init__(self) -> None:
        self._handlers: dict[str, list[MessageHandler]] = {}
        self._client: aiomqtt.Client | None = None

    def subscribe(self, topic_pattern: str, handler: MessageHandler) -> None:
        self._handlers.setdefault(topic_pattern, []).append(handler)

    async def publish(self, topic: str, payload: dict[str, Any], qos: int = 1) -> None:
        if self._client is None:
            logger.warning("mqtt_publish_skipped", topic=topic, reason="client_not_connected")
            return
        await self._client.publish(topic, json.dumps(payload).encode(), qos=qos)

    async def run(self) -> None:
        backoff = 1
        while True:
            try:
                async with aiomqtt.Client(
                    hostname=settings.mqtt_host,
                    port=settings.mqtt_port,
                    username=settings.mqtt_username,
                    password=settings.mqtt_password,
                    identifier=settings.mqtt_client_id,
                ) as client:
                    self._client = client
                    backoff = 1
                    logger.info("mqtt_connected", host=settings.mqtt_host)

                    for pattern in self._handlers:
                        await client.subscribe(pattern, qos=1)
                        logger.info("mqtt_subscribed", topic=pattern)

                    async for message in client.messages:
                        topic = str(message.topic)
                        try:
                            payload = json.loads(message.payload)
                        except (json.JSONDecodeError, UnicodeDecodeError):
                            logger.warning("mqtt_bad_payload", topic=topic)
                            continue

                        for pattern, handlers in self._handlers.items():
                            if self._matches(pattern, topic):
                                for handler in handlers:
                                    asyncio.create_task(handler(topic, payload))

            except aiomqtt.MqttError as exc:
                logger.error("mqtt_disconnected", error=str(exc), retry_in=backoff)
                self._client = None
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)

    @staticmethod
    def _matches(pattern: str, topic: str) -> bool:
        pattern_parts = pattern.split("/")
        topic_parts = topic.split("/")
        if len(pattern_parts) != len(topic_parts) and "#" not in pattern_parts:
            return False
        for p, t in zip(pattern_parts, topic_parts):
            if p == "#":
                return True
            if p != "+" and p != t:
                return False
        return len(pattern_parts) == len(topic_parts)


_mqtt_client: MQTTClient | None = None


def get_mqtt_client() -> MQTTClient:
    global _mqtt_client
    if _mqtt_client is None:
        _mqtt_client = MQTTClient()
    return _mqtt_client
