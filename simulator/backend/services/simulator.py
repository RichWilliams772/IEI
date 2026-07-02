import math
import time
from typing import Any, Dict, List, Optional

from ..models import (
    AsyncGenerator,
    Breaker,
    Bus,
    Component,
    ConsumerLoad,
    GSU,
    Load,
    Meter,
    Model,
    Source,
    SynchronousGenerator,
    SystemState,
    Transformer,
    TransmissionOwner,
)
from .events import EventScheduler
from .protection import ProtectionSystem


def normalize_voltage_kv(value, unit: str = "kV") -> float:
    if value is None:
        return 0.0
    voltage = float(value)
    normalized_unit = (unit or "kV").strip().lower()
    if normalized_unit in ("kv", "kilovolt", "kilovolts"):
        return voltage
    if normalized_unit in ("v", "volt", "volts"):
        return voltage / 1000.0
    raise ValueError(f"Unsupported voltage unit: {unit}")


def normalize_legacy_voltage_kv(value) -> float:
    if value is None:
        return 0.0
    voltage = float(value)
    if abs(voltage) > 1000:
        return normalize_voltage_kv(voltage, "V")
    return normalize_voltage_kv(voltage, "kV")


def transformer_output_voltage_kv(input_voltage_kv: float, primary_voltage_kv: float, secondary_voltage_kv: float) -> float:
    if input_voltage_kv is None or input_voltage_kv <= 0:
        raise ValueError("input bus voltage must be known and energized")
    if primary_voltage_kv is None or primary_voltage_kv <= 0:
        raise ValueError("transformer primary_voltage_kV must be greater than 0")
    if secondary_voltage_kv is None or secondary_voltage_kv <= 0:
        raise ValueError("transformer secondary_voltage_kV must be greater than 0")
    return input_voltage_kv * (secondary_voltage_kv / primary_voltage_kv)


def format_voltage_for_display(voltage_kv: float) -> str:
    if voltage_kv is None:
        return "--"
    if abs(voltage_kv) < 1:
        return f"{voltage_kv * 1000:.0f} V"
    return f"{voltage_kv:.3f} kV"


class Simulator:
    """A basic single-line steady-state simulator.

    Components are evaluated left-to-right by their diagram x-position. This is
    intentionally simple and matches the educational model in example_model.json.
    """

    def __init__(self, model: Model, protection=None, events=None, scenario_id: str = "default", setpoint_service=None):
        self.model = model
        self.setpoint_service = setpoint_service
        self.protection_system = ProtectionSystem(protection or [])
        self.event_scheduler = EventScheduler(events or [])
        self.scenario_id = scenario_id
        self.state = SystemState(components={})
        self.last_simulation_time = time.time()
        self.start_time = time.time()
        self.daily_profile_enabled = False
        self.daily_profile_duration_seconds = 86400.0
        self.daily_profile_started_at = time.time()
        self._controlled_active_power_mw: Dict[str, float] = {}
        self._controlled_reactive_power_mvar: Dict[str, float] = {}
        self._control_dt_seconds = 0.1
        self._initialize_state()
        self.state.relays = self.protection_system.initialize_state()
        self.state.scenario = scenario_id

    def _initialize_state(self):
        for component in self.model.components:
            self.state.components[component.id] = self._empty_component_state(component)

    def _empty_component_state(self, component: Component) -> Dict[str, Any]:
        state = {
            "id": component.id,
            "type": component.type,
            "name": component.name,
            "state": getattr(component, "state", None),
            "voltage": 0.0,
            "current": 0.0,
            "real_power": 0.0,
            "reactive_power": 0.0,
            "apparent_power": 0.0,
            "power_factor": None,
            "frequency": self.state.frequency,
            "energized": False,
            "equipment_state": "OFFLINE",
            "wear_percent": getattr(component, "wear_percent", 0.0),
            "wear_rate": 0.0,
            "wear_reason": "No active wear",
        }
        if isinstance(component, Transformer):
            state["derating_percent"] = component.derating_percent
            state["rated_MVA"] = component.rated_MVA
            state["effective_rated_MVA"] = self._effective_transformer_rating_mva(component)
            state["overloaded"] = False
        if self.setpoint_service is not None:
            state["setpoints"] = self.setpoint_service.state_for(component.id)
        return state

    def _ordered_components(self) -> List[Component]:
        return sorted(
            self.model.components,
            key=lambda component: (
                component.position.get("x", 0),
                component.position.get("y", 0),
                component.id,
            ),
        )

    def _find_component(self, component_id: str, component_type=None) -> Optional[Component]:
        for component in self.model.components:
            if component.id == component_id and (component_type is None or isinstance(component, component_type)):
                return component
        return None

    def _reset_dynamic_state(self):
        for component in self.model.components:
            self.state.components[component.id] = self._empty_component_state(component)

    def _voltage_to_kv(self, voltage_level) -> float:
        voltage_key = getattr(voltage_level, "value", voltage_level)
        voltage_map = {
            "13.8 kV": 13.8,
            "138 kV": 138.0,
            "12 kV": 12.0,
            "600 V": 0.6,
            "480 V": 0.48,
            "240 V": 0.24,
        }
        return voltage_map.get(str(voltage_key), 0.0)

    def _transformer_nameplate_kv(self, transformer: Transformer) -> tuple:
        primary = getattr(transformer, "primary_voltage_kV", None) or self._voltage_to_kv(transformer.primary_voltage)
        secondary = getattr(transformer, "secondary_voltage_kV", None) or self._voltage_to_kv(transformer.secondary_voltage)
        return primary, secondary

    def _calculate_transformer_voltage(self, transformer: Transformer, input_voltage_kv: float) -> float:
        """Calculate transformer output voltage in kV from its own nameplate ratio."""
        tap_multiplier = self._tap_multiplier(transformer)
        if transformer.turns_ratio is not None:
            if input_voltage_kv is None or input_voltage_kv <= 0:
                raise ValueError("input bus voltage must be known and energized")
            return input_voltage_kv * transformer.turns_ratio * tap_multiplier

        primary_kv, secondary_kv = self._transformer_nameplate_kv(transformer)
        return transformer_output_voltage_kv(input_voltage_kv, primary_kv, secondary_kv) * tap_multiplier

    def _tap_multiplier(self, transformer: Transformer) -> float:
        if not isinstance(transformer, GSU):
            return 1.0
        half_steps = transformer.number_of_tap_steps // 2
        tap_position = min(max(transformer.tap_position, -half_steps), half_steps)
        step_percent = transformer.percent_per_tap_step / 100.0
        return max(1.0 + tap_position * step_percent, 0.01)

    def _effective_transformer_rating_mva(self, transformer: Transformer) -> Optional[float]:
        if transformer.rated_MVA is None:
            return None
        derating = min(max(transformer.derating_percent, 0.0), 100.0)
        return transformer.rated_MVA * (1.0 - derating / 100.0)

    def _downstream_load_mva(self) -> float:
        totals = self._power_totals()
        return math.hypot(totals["load_MW"], totals["load_MVAR"])

    def _calculate_current(self, real_power_kw: float, voltage_kv: float, power_factor: float) -> float:
        if voltage_kv <= 0 or power_factor <= 0:
            return 0.0
        apparent_power_kva = real_power_kw / power_factor
        return apparent_power_kva / voltage_kv

    def _power_values(self, real_power_kw: float, reactive_power_kvar: float) -> tuple:
        apparent_power_kva = math.hypot(real_power_kw, reactive_power_kvar)
        power_factor = abs(real_power_kw) / apparent_power_kva if apparent_power_kva else None
        return real_power_kw, reactive_power_kvar, apparent_power_kva, power_factor

    def _calculate_power(self, real_power_kw: float, power_factor: float) -> tuple:
        if power_factor <= 0:
            return 0.0, 0.0, 0.0
        apparent_power_kva = real_power_kw / power_factor
        reactive_power_kvar = math.sqrt(max(apparent_power_kva**2 - real_power_kw**2, 0.0))
        return real_power_kw, reactive_power_kvar, apparent_power_kva

    def _power_totals(self) -> Dict[str, float]:
        totals = {
            "generation_MW": 0.0,
            "generation_MVAR": 0.0,
            "load_MW": 0.0,
            "load_MVAR": 0.0,
            "import_MW": 0.0,
            "export_MW": 0.0,
        }
        for component in self.model.components:
            if isinstance(component, SynchronousGenerator):
                totals["generation_MW"] += self._synchronous_generator_active_mw(component)
                totals["generation_MVAR"] += self._synchronous_generator_reactive_mvar(component)
            elif isinstance(component, AsyncGenerator) and component.is_operational:
                totals["generation_MW"] += component.power_rating / 1000
                totals["generation_MVAR"] += component.reactive_power_setpoint_MVAR
            elif isinstance(component, Load):
                real_kw, reactive_kvar, _ = self._calculate_power(self._load_power(component), component.power_factor)
                totals["load_MW"] += real_kw / 1000
                totals["load_MVAR"] += reactive_kvar / 1000
            elif isinstance(component, ConsumerLoad):
                real_kw, reactive_kvar, _ = self._calculate_power(self._consumer_load_power(component), component.power_factor)
                totals["load_MW"] += real_kw / 1000
                totals["load_MVAR"] += reactive_kvar / 1000
            elif isinstance(component, TransmissionOwner):
                totals["import_MW"] += component.import_setpoint_MW * self._profile_multiplier()
                totals["load_MW"] += self._transmission_owner_active_mw(component)
                totals["load_MVAR"] += self._transmission_owner_reactive_mvar(component)
        return totals

    def _mvar_mismatch(self) -> float:
        totals = self._power_totals()
        return totals["load_MVAR"] - totals["generation_MVAR"]

    def _mw_mismatch(self) -> float:
        totals = self._power_totals()
        return totals["load_MW"] - totals["generation_MW"] - totals["import_MW"]

    def voltage_from_reactive_power_balance(self, source: Source) -> float:
        voltage_default = normalize_legacy_voltage_kv(source.voltage_default) or self._voltage_to_kv(source.voltage_rating)
        voltage_lower = normalize_legacy_voltage_kv(source.voltage_lower_limit) if source.voltage_lower_limit is not None else voltage_default
        voltage_upper = normalize_legacy_voltage_kv(source.voltage_upper_limit) if source.voltage_upper_limit is not None else voltage_default
        sag_multiplier = min(max(source.voltage_sag_multiplier, 0.0), 1.0)
        reactive_capability = source.reactive_power_capability_MVAR or 0.0
        self.state.daily_profile.setdefault("voltage_control_effort", 0.0)
        if reactive_capability <= 0:
            return voltage_default * sag_multiplier

        mvar_mismatch = self._mvar_mismatch()
        voltage_deadband = normalize_legacy_voltage_kv(source.voltage_db) if source.voltage_db is not None else 0.0
        reactive_deadband = voltage_deadband / max(abs(voltage_default - voltage_lower), abs(voltage_upper - voltage_default), 1.0) * reactive_capability
        self.state.daily_profile["MVAR_mismatch"] = mvar_mismatch
        if mvar_mismatch >= 0:
            residual_voltage = voltage_default - (abs(mvar_mismatch) / reactive_capability) * (voltage_default - voltage_lower)
        else:
            residual_voltage = voltage_default + (abs(mvar_mismatch) / reactive_capability) * (voltage_upper - voltage_default)
        residual_voltage = min(max(residual_voltage, voltage_lower), voltage_upper)
        if abs(mvar_mismatch) <= reactive_deadband:
            self.state.daily_profile["voltage_control_effort"] = 0.0
            return residual_voltage * sag_multiplier

        available_span = max(reactive_capability - reactive_deadband, 0.001)
        effort = min(max((abs(mvar_mismatch) - reactive_deadband) / available_span, 0.0), 1.0)
        self.state.daily_profile["voltage_control_effort"] = effort
        if mvar_mismatch >= 0:
            return (voltage_default - effort * (voltage_default - voltage_lower)) * sag_multiplier
        return (voltage_default + effort * (voltage_upper - voltage_default)) * sag_multiplier

    def apply_generator_q_droop(self, source: Source) -> float:
        self._apply_generator_reactive_power_correction(source)
        return self.voltage_from_reactive_power_balance(source)

    def frequency_from_active_power_balance(self, source: Source) -> float:
        meter = next((component for component in self.model.components if isinstance(component, Meter)), None)
        if meter is None or meter.frequency_default is None:
            return self.state.frequency

        frequency_default = meter.frequency_default
        frequency_lower = meter.frequency_lower_limit if meter.frequency_lower_limit is not None else frequency_default
        frequency_upper = meter.frequency_upper_limit if meter.frequency_upper_limit is not None else frequency_default
        frequency_db = meter.frequency_db or 0.0
        rating_mw = source.active_power_rating_MW or 0.0
        self.state.daily_profile.setdefault("frequency_control_effort", 0.0)
        if rating_mw <= 0:
            return frequency_default

        mw_mismatch = self._mw_mismatch()
        droop_span = max(rating_mw, 0.001)
        active_deadband_mw = min(max((frequency_db / max(frequency_default - frequency_lower, frequency_upper - frequency_default, 0.001)) * droop_span, 0.0), droop_span)
        self.state.daily_profile["MW_mismatch"] = mw_mismatch
        frequency_span = max(frequency_default - frequency_lower, frequency_upper - frequency_default)
        residual_frequency = frequency_default - (mw_mismatch / droop_span) * frequency_span
        residual_frequency = min(max(residual_frequency, frequency_lower), frequency_upper)
        if abs(mw_mismatch) <= active_deadband_mw:
            self.state.daily_profile["frequency_control_effort"] = 0.0
            return residual_frequency
        available_span = max(droop_span - active_deadband_mw, 0.001)
        effort = min(max((abs(mw_mismatch) - active_deadband_mw) / available_span, 0.0), 1.0)
        self.state.daily_profile["frequency_control_effort"] = effort
        calculated = frequency_default - math.copysign(effort * frequency_span, mw_mismatch)
        return min(max(calculated, frequency_lower), frequency_upper)

    def apply_generator_p_droop(self, source: Source) -> float:
        self._apply_generator_active_power_correction(source)
        return self.frequency_from_active_power_balance(source)

    def _online_synchronous_generators(self) -> List[SynchronousGenerator]:
        return [
            component
            for component in self.model.components
            if isinstance(component, SynchronousGenerator)
            and component.operational_state.upper() == "ONLINE"
        ]

    def _synchronous_generator_active_mw(self, generator: SynchronousGenerator) -> float:
        return self._controlled_active_power_mw.get(generator.id, generator.active_power_setpoint_MW)

    def _synchronous_generator_reactive_mvar(self, generator: SynchronousGenerator) -> float:
        return self._controlled_reactive_power_mvar.get(generator.id, generator.reactive_power_setpoint_MVAR)

    def _apply_generator_active_power_correction(self, source: Source) -> None:
        generators = [
            generator
            for generator in self._online_synchronous_generators()
            if generator.governor_enabled
        ]
        if not generators:
            return

        remaining_mismatch = self._mw_mismatch()
        if abs(remaining_mismatch) <= 1e-6:
            return

        response_fraction = min(max(self._control_dt_seconds / 2.0, 0.02), 0.35)
        for generator in generators:
            generators_left = len(generators) - generators.index(generator)
            requested_change = (remaining_mismatch / max(generators_left, 1)) * response_fraction
            plant_share_mw = (source.active_power_rating_MW or 0.0) / max(len(generators), 1)
            machine_limit_mw = generator.rated_MVA * generator.target_power_factor
            upper_mw = max(min(machine_limit_mw, plant_share_mw), 0.0)
            current_mw = self._synchronous_generator_active_mw(generator)
            next_mw = min(max(current_mw + requested_change, 0.0), upper_mw)
            applied_change = next_mw - current_mw
            self._controlled_active_power_mw[generator.id] = next_mw
            remaining_mismatch -= applied_change
            if abs(remaining_mismatch) <= 1e-6:
                break

    def _apply_generator_reactive_power_correction(self, source: Source) -> None:
        generators = [
            generator
            for generator in self._online_synchronous_generators()
            if generator.AVR_enabled
        ]
        if not generators:
            return

        remaining_mismatch = self._mvar_mismatch()
        if abs(remaining_mismatch) <= 1e-6:
            return

        response_fraction = min(max(self._control_dt_seconds / 2.5, 0.015), 0.30)
        for generator in generators:
            generators_left = len(generators) - generators.index(generator)
            requested_change = (remaining_mismatch / max(generators_left, 1)) * response_fraction
            active_mw = abs(self._synchronous_generator_active_mw(generator))
            machine_capability = math.sqrt(max(generator.rated_MVA**2 - active_mw**2, 0.0))
            plant_share_mvar = (source.reactive_power_capability_MVAR or 0.0) / max(len(generators), 1)
            reactive_capability = min(machine_capability, plant_share_mvar)
            current_mvar = self._synchronous_generator_reactive_mvar(generator)
            next_mvar = min(
                max(current_mvar + requested_change, -reactive_capability),
                reactive_capability,
            )
            applied_change = next_mvar - current_mvar
            self._controlled_reactive_power_mvar[generator.id] = next_mvar
            remaining_mismatch -= applied_change
            if abs(remaining_mismatch) <= 1e-6:
                break

    def _apply_frequency_droop_control(self, meter: Meter, frequency: float) -> float:
        if meter.frequency_db is None or meter.frequency_default is None:
            return frequency

        frequency_deviation = frequency - meter.frequency_default
        if abs(frequency_deviation) <= meter.frequency_db:
            return meter.frequency_default
        if frequency_deviation > 0:
            return meter.frequency_default + meter.frequency_db
        return meter.frequency_default - meter.frequency_db

    def _consumer_load_power(self, consumer_load: ConsumerLoad) -> float:
        profile = self._daily_profile_state()
        multiplier = profile["load_multiplier"] if profile["enabled"] else 1.0
        base_power = consumer_load.power_rating * multiplier
        if consumer_load.is_unexpected_draw_active:
            return base_power * (consumer_load.unexpected_draw_multiplier or 1.0)
        return base_power

    def _load_power(self, load: Load) -> float:
        profile = self._daily_profile_state()
        multiplier = profile["load_multiplier"] if profile["enabled"] else 1.0
        return load.power_rating * multiplier

    def _profile_multiplier(self) -> float:
        profile = self._daily_profile_state()
        return profile["load_multiplier"] if profile["enabled"] else 1.0

    def _transmission_owner_active_mw(self, owner: TransmissionOwner) -> float:
        return owner.export_setpoint_MW * self._profile_multiplier()

    def _transmission_owner_reactive_mvar(self, owner: TransmissionOwner) -> float:
        return owner.reactive_setpoint_MVAR * self._profile_multiplier()

    def configure_daily_profile(self, enabled: bool, duration_seconds: float = None) -> Dict[str, Any]:
        self.daily_profile_enabled = bool(enabled)
        if duration_seconds is not None:
            self.daily_profile_duration_seconds = max(float(duration_seconds), 1.0)
        self.daily_profile_started_at = time.time()
        self.start_time = time.time()
        return self._daily_profile_state()

    def _daily_profile_state(self) -> Dict[str, Any]:
        duration = max(float(self.daily_profile_duration_seconds), 1.0)
        elapsed_real_seconds = max(time.time() - self.daily_profile_started_at, 0.0)
        day_fraction = (elapsed_real_seconds / duration) % 1.0
        simulated_hour = day_fraction * 24.0
        sinusoid = (math.sin(2 * math.pi * (simulated_hour - 11.0) / 24.0) + 1.0) / 2.0
        load_multiplier = 0.45 + 0.55 * sinusoid
        return {
            "enabled": self.daily_profile_enabled,
            "duration_seconds": duration,
            "elapsed_real_seconds": elapsed_real_seconds,
            "simulated_hour": simulated_hour,
            "day_fraction": day_fraction,
            "load_multiplier": load_multiplier,
        }

    def _apply_daily_profile_targets(self, source: Source) -> None:
        profile = self._daily_profile_state()
        self.state.daily_profile = profile

    def _set_load_state(self, component: Component, real_power_kw: float, power_factor: float, voltage_kv: float):
        current = self._calculate_current(real_power_kw, voltage_kv, power_factor)
        real_power, reactive_power, apparent_power = self._calculate_power(real_power_kw, power_factor)
        state = self.state.components[component.id]
        state.update(
            {
                "voltage": voltage_kv,
                "current": current,
                "real_power": real_power,
                "reactive_power": reactive_power,
                "apparent_power": apparent_power,
                "power_factor": power_factor,
                "frequency": self.state.frequency,
                "energized": True,
                "equipment_state": "NORMAL",
            }
        )

    def _set_power_state(
        self,
        component: Component,
        real_power_kw: float,
        reactive_power_kvar: float,
        voltage_kv: float,
        equipment_state: str = "NORMAL",
    ):
        real_power, reactive_power, apparent_power, power_factor = self._power_values(
            real_power_kw,
            reactive_power_kvar,
        )
        current = apparent_power / voltage_kv if voltage_kv > 0 else 0.0
        self.state.components[component.id].update(
            {
                "voltage": voltage_kv,
                "current": current,
                "real_power": real_power,
                "reactive_power": reactive_power,
                "apparent_power": apparent_power,
                "power_factor": power_factor,
                "frequency": self.state.frequency,
                "energized": voltage_kv > 0,
                "equipment_state": equipment_state,
            }
        )

    def simulate_step(self) -> SystemState:
        if self.setpoint_service is not None:
            self.setpoint_service.apply_system_state(self)
        for component in self.model.components:
            if isinstance(component, SynchronousGenerator):
                self._controlled_active_power_mw.setdefault(component.id, component.active_power_setpoint_MW)
                self._controlled_reactive_power_mvar.setdefault(component.id, component.reactive_power_setpoint_MVAR)
        previous_time = self.last_simulation_time
        self.last_simulation_time = time.time()
        dt_seconds = max(self.last_simulation_time - previous_time, 0.0)
        configured_step = (self.model.sampling_rate_ms or 100) / 1000 if self.model.sampling_rate_ms else 1.0
        self._control_dt_seconds = min(max(configured_step, 0.016), 1.0)
        self.state.elapsed_seconds = self.last_simulation_time - self.start_time
        applied_events = self.event_scheduler.apply_due_events(self, self.state.elapsed_seconds)
        for event in applied_events:
            self.state.events.append(
                {
                    "id": event.id,
                    "type": event.type,
                    "target_id": event.target_id,
                    "time_seconds": event.time_seconds,
                    "applied_at": self.state.elapsed_seconds,
                    "description": event.description,
                }
            )
        self._reset_dynamic_state()

        source = next((component for component in self.model.components if isinstance(component, Source)), None)
        if source is None:
            self.state.timestamp = time.time()
            return self.state
        self._apply_daily_profile_targets(source)
        self.state.frequency = self.apply_generator_p_droop(source)

        current_voltage = self.apply_generator_q_droop(source)
        path_energized = True

        self.state.components[source.id].update(
            {
                "voltage": current_voltage,
                "frequency": self.state.frequency,
                "energized": True,
                "equipment_state": "NORMAL",
                "voltage_sag_multiplier": source.voltage_sag_multiplier,
            }
        )

        for component in self._ordered_components():
            state = self.state.components[component.id]
            if isinstance(component, Source):
                continue

            if isinstance(component, Bus):
                if path_energized:
                    state.update({"voltage": current_voltage, "frequency": self.state.frequency, "energized": True, "equipment_state": "NORMAL"})

            elif isinstance(component, Transformer):
                if path_energized:
                    current_voltage = self._calculate_transformer_voltage(component, current_voltage)
                    effective_rating = self._effective_transformer_rating_mva(component)
                    downstream_load_mva = self._downstream_load_mva()
                    overloaded = effective_rating is not None and downstream_load_mva > effective_rating
                    equipment_state = "WARNING" if overloaded or component.wear_percent >= 80 else "NORMAL"
                    state.update({
                        "voltage": current_voltage,
                        "frequency": self.state.frequency,
                        "energized": current_voltage > 0,
                        "equipment_state": equipment_state if current_voltage > 0 else "OFFLINE",
                        "rated_MVA": component.rated_MVA,
                        "derating_percent": component.derating_percent,
                        "effective_rated_MVA": effective_rating,
                        "downstream_load_MVA": downstream_load_mva,
                        "overloaded": overloaded,
                    })

            elif isinstance(component, Breaker):
                state["failed"] = component.failed
                if component.failed:
                    state["equipment_state"] = "FAILED"
                if path_energized:
                    state.update({"voltage": current_voltage, "frequency": self.state.frequency, "energized": True})
                    if not component.failed:
                        state["equipment_state"] = "NORMAL" if component.state else "TRIPPED"
                if not component.state:
                    path_energized = False
                    current_voltage = 0.0

            elif isinstance(component, Load):
                if path_energized:
                    self._set_load_state(component, self._load_power(component), component.power_factor, current_voltage)

            elif isinstance(component, ConsumerLoad):
                actual_power = self._consumer_load_power(component)
                state.update(
                    {
                        "unexpected_draw_active": component.is_unexpected_draw_active,
                        "unexpected_draw_multiplier": component.unexpected_draw_multiplier,
                        "base_power": component.power_rating,
                        "actual_power": actual_power,
                        "equipment_state": "WARNING" if actual_power > component.power_rating else state.get("equipment_state", "OFFLINE"),
                    }
                )
                if path_energized:
                    self._set_load_state(
                        component,
                        actual_power,
                        component.power_factor,
                        current_voltage,
                    )
                    if actual_power > component.power_rating:
                        state["equipment_state"] = "WARNING"

            elif isinstance(component, SynchronousGenerator):
                online = component.operational_state.upper() == "ONLINE"
                state["operational_state"] = component.operational_state
                if component.operational_state.upper() == "TRIPPED":
                    state["equipment_state"] = "TRIPPED"
                else:
                    state["equipment_state"] = "READY" if path_energized and not online else "OFFLINE"
                if path_energized and online:
                    self._set_power_state(
                        component,
                        self._synchronous_generator_active_mw(component) * 1000,
                        self._synchronous_generator_reactive_mvar(component) * 1000,
                        current_voltage,
                    )

            elif isinstance(component, AsyncGenerator):
                state["is_operational"] = component.is_operational
                state["operational_state"] = component.operational_state
                if component.operational_state.upper() == "TRIPPED":
                    state["equipment_state"] = "TRIPPED"
                else:
                    state["equipment_state"] = "READY" if path_energized and not component.is_operational else "OFFLINE"
                if path_energized and component.is_operational:
                    self._set_power_state(
                        component,
                        component.power_rating,
                        component.reactive_power_setpoint_MVAR * 1000,
                        current_voltage,
                    )

            elif isinstance(component, TransmissionOwner):
                if path_energized:
                    effective_import_mw = component.import_setpoint_MW * self._profile_multiplier()
                    effective_load_mw = self._transmission_owner_active_mw(component)
                    effective_reactive_mvar = self._transmission_owner_reactive_mvar(component)
                    net_import_kw = (effective_import_mw + effective_load_mw) * 1000
                    reactive_kvar = effective_reactive_mvar * 1000
                    owner_voltage = current_voltage * component.target_voltage_pu
                    self._set_power_state(component, net_import_kw, reactive_kvar, owner_voltage)
                    state["frequency"] = self.state.frequency
                    state["import_MW"] = effective_import_mw
                    state["base_import_MW"] = component.import_setpoint_MW
                    state["export_MW"] = 0.0
                    state["base_export_MW"] = component.export_setpoint_MW
                    state["active_power_MW"] = effective_load_mw
                    state["load_MW"] = effective_load_mw
                    state["reactive_MVAR"] = effective_reactive_mvar
                    state["base_reactive_MVAR"] = component.reactive_setpoint_MVAR

            elif isinstance(component, Meter):
                if path_energized:
                    frequency = self._apply_frequency_droop_control(component, self.state.frequency)
                    state.update({"voltage": current_voltage, "frequency": frequency, "energized": True, "equipment_state": "NORMAL"})

        self._update_meter_readings()
        self._update_power_balance()
        self.protection_system.evaluate(self, dt_seconds)
        self._update_equipment_wear(max(dt_seconds, self._control_dt_seconds))
        self.state.timestamp = time.time()
        return self.state

    def _clamp_wear(self, value: float) -> float:
        return min(max(float(value or 0.0), 0.0), 100.0)

    def _add_wear(self, component: Component, rate_percent_per_hour: float, reason: str, dt_seconds: float) -> None:
        point = self.state.components.get(component.id)
        if point is None:
            return
        current_wear = self._clamp_wear(getattr(component, "wear_percent", 0.0))
        rate = max(float(rate_percent_per_hour or 0.0), 0.0)
        if rate > 0 and dt_seconds > 0:
            current_wear = self._clamp_wear(current_wear + rate * (dt_seconds / 3600.0))
            component.wear_percent = current_wear
        else:
            component.wear_percent = current_wear
        point["wear_percent"] = current_wear
        point["wear_rate"] = rate
        point["wear_reason"] = reason if rate > 0 else "No active wear"
        if current_wear >= 80.0 and point.get("equipment_state") in ("NORMAL", "READY"):
            point["equipment_state"] = "WARNING"

    def _update_equipment_wear(self, dt_seconds: float) -> None:
        for component in self.model.components:
            point = self.state.components.get(component.id, {})
            rate = 0.0
            reason = "No active wear"

            if point.get("energized") and isinstance(component, (Transformer, Breaker, Load, ConsumerLoad, SynchronousGenerator, AsyncGenerator)):
                rate = 0.001
                reason = "Normal operation"

            if isinstance(component, Transformer):
                if point.get("overloaded"):
                    effective_rating = point.get("effective_rated_MVA") or point.get("rated_MVA") or 0.0
                    downstream_load = point.get("downstream_load_MVA") or 0.0
                    overload_ratio = downstream_load / effective_rating if effective_rating > 0 else 2.0
                    rate = max(rate, 4.0 * max(overload_ratio - 1.0, 0.25))
                    reason = "Transformer overload"
                elif component.derating_percent > 0:
                    rate = max(rate, 0.2 + component.derating_percent / 100.0)
                    reason = "Transformer derating"

            elif isinstance(component, Breaker):
                if component.failed or point.get("failed"):
                    rate = max(rate, 4.0)
                    reason = "Breaker failed operation"
                elif point.get("equipment_state") == "TRIPPED":
                    rate = max(rate, 0.5)
                    reason = "Breaker tripped"

            elif isinstance(component, (Load, ConsumerLoad)):
                base_power = point.get("base_power", getattr(component, "power_rating", 0.0)) or 0.0
                actual_power = point.get("actual_power", point.get("real_power", 0.0)) or 0.0
                if base_power > 0 and actual_power > base_power:
                    overload_ratio = actual_power / base_power
                    rate = max(rate, 2.0 * (overload_ratio - 1.0))
                    reason = "Load above rating"

            elif isinstance(component, (SynchronousGenerator, AsyncGenerator)):
                if point.get("equipment_state") == "TRIPPED":
                    rate = max(rate, 2.0)
                    reason = "Generator tripped"

            self._add_wear(component, rate, reason, dt_seconds)

    def _update_meter_readings(self):
        ordered = self._ordered_components()
        for meter in [component for component in ordered if isinstance(component, Meter)]:
            meter_state = self.state.components[meter.id]
            if not meter_state["energized"]:
                continue

            meter_x = meter.position.get("x", 0)
            real_power = 0.0
            reactive_power = 0.0
            for component in ordered:
                component_state = self.state.components[component.id]
                component_x = component.position.get("x", 0)
                if component_x < meter_x or not component_state.get("energized"):
                    continue
                if isinstance(component, (Load, ConsumerLoad, SynchronousGenerator, AsyncGenerator, TransmissionOwner)):
                    component_nominal_voltage = self._voltage_to_kv(component.voltage_rating)
                    meter_nominal_voltage = self._voltage_to_kv(meter.voltage_rating)
                    if component_nominal_voltage and abs(component_nominal_voltage - meter_nominal_voltage) <= 0.001:
                        real_power += component_state.get("real_power", 0.0)
                        reactive_power += component_state.get("reactive_power", 0.0)

            apparent_power = math.hypot(real_power, reactive_power)
            meter_state["real_power"] = real_power
            meter_state["reactive_power"] = reactive_power
            meter_state["apparent_power"] = apparent_power
            meter_state["current"] = apparent_power / meter_state["voltage"] if meter_state["voltage"] else 0.0
            meter_state["power_factor"] = abs(real_power) / apparent_power if apparent_power else None

    def _update_power_balance(self):
        generation_kw = 0.0
        generation_kvar = 0.0
        load_kw = 0.0
        load_kvar = 0.0
        import_kw = 0.0
        export_kw = 0.0
        plant_power_factor_target = 1.0

        for component in self.model.components:
            point = self.state.components[component.id]
            if not point.get("energized"):
                continue
            if isinstance(component, (SynchronousGenerator, AsyncGenerator)):
                generation_kw += point.get("real_power", 0.0)
                generation_kvar += point.get("reactive_power", 0.0)
            elif isinstance(component, (Load, ConsumerLoad)):
                load_kw += point.get("real_power", 0.0)
                load_kvar += point.get("reactive_power", 0.0)
            elif isinstance(component, TransmissionOwner):
                import_kw += component.import_setpoint_MW * self._profile_multiplier() * 1000
                load_kw += self._transmission_owner_active_mw(component) * 1000
                load_kvar += point.get("reactive_power", 0.0)
                owner_real = abs(point.get("real_power", 0.0))
                owner_apparent = point.get("apparent_power", 0.0)
                if owner_apparent:
                    plant_power_factor_target = owner_real / owner_apparent

        net_real_kw = generation_kw + import_kw - export_kw - load_kw
        net_reactive_kvar = generation_kvar - load_kvar
        apparent_kva = math.hypot(net_real_kw, net_reactive_kvar)
        net_power_factor = abs(net_real_kw) / apparent_kva if apparent_kva else 1.0
        served_real_kw = load_kw + export_kw
        served_reactive_kvar = load_kvar
        served_apparent_kva = math.hypot(served_real_kw, served_reactive_kvar)
        served_power_factor = abs(served_real_kw) / served_apparent_kva if served_apparent_kva else 1.0
        self.state.power_balance = {
            "generation_MW": generation_kw / 1000,
            "generation_MVAR": generation_kvar / 1000,
            "load_MW": load_kw / 1000,
            "load_MVAR": load_kvar / 1000,
            "import_MW": import_kw / 1000,
            "export_MW": export_kw / 1000,
            "net_MW": net_real_kw / 1000,
            "net_MVAR": net_reactive_kvar / 1000,
            "net_MVA": apparent_kva / 1000,
            "power_factor": served_power_factor,
            "net_power_factor": net_power_factor,
            "plant_power_factor_target": plant_power_factor_target,
            "source_balance_MW": -net_real_kw / 1000,
            "source_balance_MVAR": -net_reactive_kvar / 1000,
        }

    def update_breaker_state(self, breaker_id: str, new_state: bool) -> bool:
        breaker = self._find_component(breaker_id, Breaker)
        if breaker is None:
            return False
        if breaker.failed:
            return False
        if breaker.state != new_state:
            breaker.wear_percent = self._clamp_wear(breaker.wear_percent + 0.05)
        breaker.state = new_state
        self.state.components[breaker_id]["state"] = new_state
        self.state.components[breaker_id]["wear_percent"] = breaker.wear_percent
        self.state.components[breaker_id]["wear_reason"] = "Breaker operation"
        if new_state:
            self.state.components[breaker_id]["tripped"] = False
            self.state.components[breaker_id]["trip_source"] = None
        return True

    def update_consumer_load_draw(self, consumer_load_id: str, unexpected_draw_active: bool, multiplier: float = None) -> bool:
        consumer_load = self._find_component(consumer_load_id, ConsumerLoad)
        if consumer_load is None:
            return False
        consumer_load.is_unexpected_draw_active = unexpected_draw_active
        if multiplier is not None:
            consumer_load.unexpected_draw_multiplier = multiplier
        return True

    def update_async_generator_state(self, generator_id: str, operational: bool) -> bool:
        generator = self._find_component(generator_id, AsyncGenerator)
        if generator is None:
            return False
        generator.is_operational = operational
        generator.operational_state = "ONLINE" if operational else "OFFLINE"
        return True

    def get_component_state(self, component_id: str) -> Dict[str, Any]:
        return self.state.components.get(component_id, {})

    def get_system_state(self) -> SystemState:
        return self.state
