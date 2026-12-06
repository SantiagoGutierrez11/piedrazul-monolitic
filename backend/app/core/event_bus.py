"""
Bus de eventos en memoria (patrón Observer).

Un caso de uso publica lo que pasó, por ejemplo "appointment.scheduled", sin saber quién
escucha. Hoy escucha el monitoreo (core/monitoring.py), que cuenta los eventos y los registra
en el log; mañana podría escuchar, por ejemplo, un módulo de notificaciones.
"""
import logging
from collections import defaultdict
from typing import Callable

Handler = Callable[[str, dict], None]

logger = logging.getLogger(__name__)
_subscribers: dict[str, list[Handler]] = defaultdict(list)


def subscribe(event_name: str, handler: Handler) -> None:
    _subscribers[event_name].append(handler)


def publish(event_name: str, payload: dict) -> None:
    for handler in _subscribers[event_name]:
        try:
            handler(event_name, payload)
        except Exception:
            # Lo que publicó el evento ya se guardó: un suscriptor con errores no debe tumbarlo.
            logger.exception("Falló un suscriptor del evento %s", event_name)
