import time
from typing import Any, Dict

from ..models import AsyncGenerator, Breaker, ConsumerLoad, Source, SynchronousGenerator, Transformer


class FaultInjectionError(ValueError):
    pass


class FaultInjectionSystem:
    """Runtime-only fault injections.

    Nothing is applied until an injection is explicitly requested. Each touched
    component is snapshotted so clearing injections restores the pre-fault model.
    """

    def __init__(self):
        self.injections = {}
        self.snapshots = {}

    def list(self):
        return list(self.injections.values())

    def inject(self, simulator, fault_type: str, target_id: str, value: Any = None, multiplier: float = None, description: str = None):
        target = simulator._find_component(target_id)
        if target is None:
            raise FaultInjectionError(f"Component not found: {target_id}")

        fault_id = f"{fault_type}:{target_id}"
        self._snapshot(target)
        self._apply(target, fault_type, value, multiplier)
        injection = {
            "id": fault_id,
            "type": fault_type,
            "target_id": target_id,
            "value": value,
            "multiplier": multiplier,
            "description": description,
            "active": True,
            "injected_at": time.time(),
        }
        self.injections[fault_id] = injection
        self._publish(simulator)
        return injection

    def clear(self, simulator, fault_id: str = None):
        if fault_id is None:
            restore_ids = list(self.snapshots)
            cleared = list(self.injections)
        else:
            injection = self.injections.get(fault_id)
            if injection is None:
                raise FaultInjectionError(f"Fault injection not found: {fault_id}")
            restore_ids = [injection["target_id"]]
            cleared = [fault_id]

        for target_id in restore_ids:
            target = simulator._find_component(target_id)
            snapshot = self.snapshots.pop(target_id, None)
            if target is not None and snapshot is not None:
                for key, value in snapshot.items():
                    setattr(target, key, value)

        for item in cleared:
            self.injections.pop(item, None)
        self._publish(simulator)
        return cleared

    def _snapshot(self, target):
        if target.id in self.snapshots:
            return
        fields = {}
        for key in (
            "state",
            "failed",
            "voltage_default",
            "voltage_sag_multiplier",
            "turns_ratio",
            "derating_percent",
            "wear_percent",
            "is_operational",
            "operational_state",
            "is_unexpected_draw_active",
            "unexpected_draw_multiplier",
        ):
            if hasattr(target, key):
                fields[key] = getattr(target, key)
        self.snapshots[target.id] = fields

    def _apply(self, target, fault_type: str, value: Any, multiplier: float):
        if fault_type == "load_multiplier" and isinstance(target, ConsumerLoad):
            target.is_unexpected_draw_active = True
            target.unexpected_draw_multiplier = float(multiplier if multiplier is not None else value if value is not None else 1.5)
            return

        if fault_type == "breaker_failure" and isinstance(target, Breaker):
            target.state = False
            target.failed = True
            return

        if fault_type == "source_voltage_sag" and isinstance(target, Source):
            target.voltage_sag_multiplier = float(multiplier if multiplier is not None else value if value is not None else 0.9)
            return

        if fault_type == "transformer_outage" and isinstance(target, Transformer):
            target.turns_ratio = 0.0
            return

        if fault_type == "transformer_derating" and isinstance(target, Transformer):
            target.derating_percent = self._percent(value, multiplier, default=50.0)
            return

        if fault_type == "generator_offline" and isinstance(target, (AsyncGenerator, SynchronousGenerator)):
            if isinstance(target, AsyncGenerator):
                target.is_operational = False
            target.operational_state = "OFFLINE"
            return

        if fault_type == "generator_trip" and isinstance(target, (AsyncGenerator, SynchronousGenerator)):
            if isinstance(target, AsyncGenerator):
                target.is_operational = False
            target.operational_state = "TRIPPED"
            return

        if fault_type == "generator_online" and isinstance(target, (AsyncGenerator, SynchronousGenerator)):
            if isinstance(target, AsyncGenerator):
                target.is_operational = True
            target.operational_state = "ONLINE"
            return

        if fault_type == "equipment_wear":
            target.wear_percent = self._percent(value, multiplier, default=75.0)
            return

        raise FaultInjectionError(f"Fault type {fault_type} is not valid for {target.type}")

    def _publish(self, simulator):
        simulator.state.fault_injections = self.list()

    def _percent(self, value: Any, multiplier: float, default: float) -> float:
        raw = value if value is not None else multiplier if multiplier is not None else default
        return min(max(float(raw), 0.0), 100.0)
