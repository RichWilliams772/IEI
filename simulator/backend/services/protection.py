from typing import Dict, List

from ..models import Breaker, Relay, RelayType


class ProtectionSystem:
    """Simple relay system. Relays decide; breakers execute."""

    def __init__(self, relays: List[Relay]):
        self.relays = relays
        self.accumulators: Dict[str, float] = {relay.id: 0.0 for relay in relays}

    def reset(self):
        self.accumulators = {relay.id: 0.0 for relay in self.relays}

    def reset_relay(self, relay_id: str, simulator=None) -> bool:
        if relay_id not in self.accumulators:
            return False
        self.accumulators[relay_id] = 0.0
        if simulator is not None and relay_id in simulator.state.relays:
            simulator.state.relays[relay_id].update({
                "active": False,
                "tripped": False,
                "timer": 0.0,
                "command": None,
            })
        return True

    def initialize_state(self):
        return {
            relay.id: {
                "id": relay.id,
                "type": relay.type,
                "name": relay.name,
                "monitored_component_id": relay.monitored_component_id,
                "controlled_breaker_id": relay.controlled_breaker_id,
                "pickup": relay.pickup,
                "delay_seconds": relay.delay_seconds,
                "enabled": relay.enabled,
                "active": False,
                "tripped": False,
                "timer": 0.0,
                "command": None,
            }
            for relay in self.relays
        }

    def evaluate(self, simulator, dt_seconds: float):
        relay_states = simulator.state.relays or self.initialize_state()
        trip_commands = []

        for relay in self.relays:
            relay_state = relay_states.setdefault(relay.id, self.initialize_state()[relay.id])
            active = self._is_active(relay, simulator.state.components.get(relay.monitored_component_id, {}))
            relay_state["active"] = active

            if relay.enabled and active:
                self.accumulators[relay.id] = self.accumulators.get(relay.id, 0.0) + dt_seconds
            else:
                self.accumulators[relay.id] = 0.0

            relay_state["timer"] = self.accumulators[relay.id]
            should_trip = relay.enabled and active and self.accumulators[relay.id] >= relay.delay_seconds

            if should_trip and not relay_state.get("tripped"):
                relay_state["tripped"] = True
                relay_state["command"] = {
                    "action": "trip",
                    "breaker_id": relay.controlled_breaker_id,
                    "source_relay_id": relay.id,
                }
                trip_commands.append(relay_state["command"])

        simulator.state.relays = relay_states
        for command in trip_commands:
            breaker = simulator._find_component(command["breaker_id"], Breaker)
            if breaker is not None and not breaker.failed:
                breaker.state = False
                simulator.state.components[breaker.id]["state"] = False
                simulator.state.components[breaker.id]["tripped"] = True
                simulator.state.components[breaker.id]["trip_source"] = command["source_relay_id"]
                simulator.state.components[breaker.id]["equipment_state"] = "TRIPPED"

    def _is_active(self, relay: Relay, monitored_state: dict) -> bool:
        if not monitored_state or not monitored_state.get("energized"):
            return False

        if relay.type in (RelayType.INST_OVERCURRENT, RelayType.TIME_OVERCURRENT):
            return monitored_state.get("current", 0.0) >= relay.pickup
        if relay.type == RelayType.UNDERVOLTAGE:
            return monitored_state.get("voltage", 0.0) <= relay.pickup
        if relay.type == RelayType.OVERVOLTAGE:
            return monitored_state.get("voltage", 0.0) >= relay.pickup
        if relay.type == RelayType.UNDERFREQUENCY:
            return monitored_state.get("frequency", 60.0) <= relay.pickup
        if relay.type == RelayType.OVERFREQUENCY:
            return monitored_state.get("frequency", 60.0) >= relay.pickup
        return False
