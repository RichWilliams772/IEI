from typing import List

from ..models import AsyncGenerator, Breaker, ConsumerLoad, EventType, ScheduledEvent, Source, SynchronousGenerator, Transformer


class EventScheduler:
    """Deterministic one-shot event scheduler for training scenarios."""

    def __init__(self, events: List[ScheduledEvent]):
        self.events = sorted(events, key=lambda event: event.time_seconds)
        self.applied_event_ids = set()

    def reset(self):
        self.applied_event_ids.clear()

    def apply_due_events(self, simulator, elapsed_seconds: float):
        applied = []
        for event in self.events:
            if event.id in self.applied_event_ids or elapsed_seconds < event.time_seconds:
                continue
            self._apply_event(simulator, event)
            self.applied_event_ids.add(event.id)
            applied.append(event)
        return applied

    def _apply_event(self, simulator, event: ScheduledEvent):
        target = simulator._find_component(event.target_id)
        if target is None:
            return

        if event.type == EventType.SUDDEN_LOAD_INCREASE and isinstance(target, ConsumerLoad):
            target.is_unexpected_draw_active = True
            target.unexpected_draw_multiplier = event.multiplier or 1.5

        elif event.type == EventType.SUDDEN_LOAD_DECREASE and isinstance(target, ConsumerLoad):
            target.is_unexpected_draw_active = True
            target.unexpected_draw_multiplier = event.multiplier or 0.75

        elif event.type == EventType.BREAKER_FAILURE and isinstance(target, Breaker):
            target.state = False
            target.failed = True

        elif event.type == EventType.SOURCE_VOLTAGE_SAG and isinstance(target, Source):
            target.voltage_sag_multiplier = event.multiplier or 0.9

        elif event.type == EventType.TRANSFORMER_OUTAGE and isinstance(target, Transformer):
            target.turns_ratio = 0.0

        elif event.type == EventType.TRANSFORMER_DERATING and isinstance(target, Transformer):
            target.derating_percent = min(max(event.value if event.value is not None else 50.0, 0.0), 100.0)

        elif event.type == EventType.GENERATOR_OFFLINE and isinstance(target, AsyncGenerator):
            target.is_operational = False

        elif event.type == EventType.GENERATOR_ONLINE and isinstance(target, AsyncGenerator):
            target.is_operational = True

        elif event.type == EventType.GENERATOR_TRIP and isinstance(target, (AsyncGenerator, SynchronousGenerator)):
            if isinstance(target, AsyncGenerator):
                target.is_operational = False
            target.operational_state = "TRIPPED"

        elif event.type == EventType.EQUIPMENT_WEAR:
            target.wear_percent = min(max(event.value if event.value is not None else 75.0, 0.0), 100.0)

        elif event.type == EventType.FREQUENCY_EXCURSION:
            simulator.state.frequency = event.value if event.value is not None else simulator.state.frequency
