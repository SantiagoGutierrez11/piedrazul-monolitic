"""Bus de eventos: avisa a cada suscriptor y un suscriptor con errores no afecta a los demás."""
from app.core.event_bus import publish, subscribe


def test_every_subscriber_receives_the_event_and_its_data():
    received = []
    subscribe("prueba.recibida", lambda name, payload: received.append(("a", name, payload)))
    subscribe("prueba.recibida", lambda name, payload: received.append(("b", name, payload)))

    publish("prueba.recibida", {"appointment_id": 7})

    assert received == [
        ("a", "prueba.recibida", {"appointment_id": 7}),
        ("b", "prueba.recibida", {"appointment_id": 7}),
    ]


def test_a_failing_subscriber_does_not_stop_the_others():
    received = []

    def broken(_name, _payload):
        raise RuntimeError("falla a propósito")

    subscribe("prueba.con_error", broken)
    subscribe("prueba.con_error", lambda name, payload: received.append(payload))

    publish("prueba.con_error", {"appointment_id": 1})

    assert received == [{"appointment_id": 1}]


def test_an_event_without_subscribers_is_ignored():
    publish("prueba.sin_suscriptores", {})
