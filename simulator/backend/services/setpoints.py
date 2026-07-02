import math
from typing import Any, Dict

from ..models import AsyncGenerator, Meter, Model, Source, SynchronousGenerator, SystemConfiguration, TransmissionOwner


class SetpointError(ValueError):
    pass


class SetpointNotFoundError(SetpointError):
    pass


class SetpointService:
    def __init__(self, model: Model, config: SystemConfiguration):
        self.model = model
        self.plant_power_factor = config.plant_power_factor
        self.generation_voltage_kv = 13.8
        self.transmission_voltage_kv = config.base_system_voltage_kv
        self.system = {
            "frequency_target_Hz": config.system_frequency_hz,
            "voltage_target_kV": config.base_system_voltage_kv,
        }

    def get_all(self) -> Dict[str, Any]:
        return {
            "system": dict(self.system),
            "synchronous_generators": [
                {
                    "component_id": component.id,
                    "MW_output": component.active_power_setpoint_MW,
                    "MVAR_output": component.reactive_power_setpoint_MVAR,
                }
                for component in self.model.components
                if isinstance(component, SynchronousGenerator)
            ],
            "asynchronous_generators": [
                {
                    "component_id": component.id,
                    "reactive_support_MVAR": component.reactive_power_setpoint_MVAR,
                }
                for component in self.model.components
                if isinstance(component, AsyncGenerator)
            ],
            "transmission_owners": [
                {
                    "component_id": component.id,
                    "active_power_MW": component.export_setpoint_MW,
                    "reactive_power_MVAR": component.reactive_setpoint_MVAR,
                    "import_MW": component.import_setpoint_MW,
                    "export_MW": component.export_setpoint_MW,
                    "voltage_target_pu": component.target_voltage_pu,
                    "frequency_target_Hz": component.target_frequency_Hz,
                }
                for component in self.model.components
                if isinstance(component, TransmissionOwner)
            ],
        }

    def update(self, component_id: str, values: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(values, dict) or not values:
            raise SetpointError("setpoints must be a non-empty object")

        if component_id == "system":
            self._update_system(values)
            return {"component_id": component_id, "setpoints": dict(self.system)}

        component = next((item for item in self.model.components if item.id == component_id), None)
        if component is None:
            raise SetpointNotFoundError(f"Component not found: {component_id}")

        if isinstance(component, SynchronousGenerator):
            self._update_synchronous_generator(component, values)
            current = self._find_setpoints("synchronous_generators", component_id)
        elif isinstance(component, AsyncGenerator):
            self._update_asynchronous_generator(component, values)
            current = self._find_setpoints("asynchronous_generators", component_id)
        elif isinstance(component, TransmissionOwner):
            self._update_transmission_owner(component, values)
            current = self._find_setpoints("transmission_owners", component_id)
        else:
            raise SetpointError(f"Component does not support setpoints: {component_id}")

        return {"component_id": component_id, "setpoints": current}

    def state_for(self, component_id: str) -> Dict[str, Any]:
        if component_id == "system":
            return dict(self.system)
        for group in ("synchronous_generators", "asynchronous_generators", "transmission_owners"):
            current = self._find_setpoints(group, component_id, required=False)
            if current is not None:
                return {key: value for key, value in current.items() if key != "component_id"}
        return {}

    def apply_system_state(self, simulator) -> None:
        simulator.state.setpoints = {"system": dict(self.system)}
        source = next((item for item in simulator.model.components if isinstance(item, Source)), None)
        if source is not None:
            source.voltage_default = self.generation_voltage_kv * (
                self.system["voltage_target_kV"] / self.transmission_voltage_kv
            )
        for meter in (item for item in simulator.model.components if isinstance(item, Meter)):
            meter.frequency_default = self.system["frequency_target_Hz"]

    def _update_system(self, values: Dict[str, Any]) -> None:
        self._reject_unknown(values, {"frequency_target_Hz", "voltage_target_kV"})
        frequency = self._number(
            values.get("frequency_target_Hz", self.system["frequency_target_Hz"]),
            "frequency_target_Hz",
        )
        voltage = self._number(
            values.get("voltage_target_kV", self.system["voltage_target_kV"]),
            "voltage_target_kV",
        )
        if frequency <= 0:
            raise SetpointError("frequency_target_Hz must be greater than 0")
        if voltage <= 0:
            raise SetpointError("voltage_target_kV must be greater than 0")
        self.system["frequency_target_Hz"] = frequency
        self.system["voltage_target_kV"] = voltage

    def _update_synchronous_generator(self, component: SynchronousGenerator, values: Dict[str, Any]) -> None:
        self._reject_unknown(values, {"MW_output", "MVAR_output"})
        mw = self._number(values.get("MW_output", component.active_power_setpoint_MW), "MW_output")
        mvar = self._number(values.get("MVAR_output", component.reactive_power_setpoint_MVAR), "MVAR_output")
        if mw < 0:
            raise SetpointError("MW_output must be 0 or greater")
        if math.hypot(mw, mvar) > component.rated_MVA:
            raise SetpointError(f"MW_output and MVAR_output exceed {component.rated_MVA} MVA rating")
        component.active_power_setpoint_MW = mw
        component.reactive_power_setpoint_MVAR = mvar

    def _update_asynchronous_generator(self, component: AsyncGenerator, values: Dict[str, Any]) -> None:
        self._reject_unknown(values, {"reactive_support_MVAR"})
        reactive = self._number(
            values.get("reactive_support_MVAR", component.reactive_power_setpoint_MVAR),
            "reactive_support_MVAR",
        )
        capability = component.reactive_power_capability_MVAR or 0.0
        if abs(reactive) > capability:
            raise SetpointError(f"reactive_support_MVAR exceeds {capability} MVAR capability")
        component.reactive_power_setpoint_MVAR = reactive

    def _update_transmission_owner(self, component: TransmissionOwner, values: Dict[str, Any]) -> None:
        self._reject_unknown(
            values,
            {
                "active_power_MW",
                "reactive_power_MVAR",
                "import_MW",
                "export_MW",
                "voltage_target_pu",
                "frequency_target_Hz",
            },
        )
        if "active_power_MW" in values:
            export_mw = self._number(values["active_power_MW"], "active_power_MW")
            import_mw = 0.0
        else:
            import_mw = self._number(values.get("import_MW", component.import_setpoint_MW), "import_MW")
            export_mw = self._number(values.get("export_MW", component.export_setpoint_MW), "export_MW")
        reactive_mvar = self._reactive_from_active_power(export_mw if export_mw > 0 else import_mw)
        if import_mw < 0 or import_mw > component.maximum_import_MW:
            raise SetpointError(f"active_power_MW must be between 0 and {component.maximum_import_MW}")
        if export_mw < 0 or export_mw > component.maximum_export_MW:
            raise SetpointError(f"export_MW must be between 0 and {component.maximum_export_MW}")
        if import_mw > 0 and export_mw > 0:
            raise SetpointError("import_MW and export_MW cannot both be greater than 0")

        voltage = self._number(values.get("voltage_target_pu", component.target_voltage_pu), "voltage_target_pu")
        frequency = self._number(
            values.get("frequency_target_Hz", component.target_frequency_Hz),
            "frequency_target_Hz",
        )
        if voltage <= 0:
            raise SetpointError("voltage_target_pu must be greater than 0")
        if frequency <= 0:
            raise SetpointError("frequency_target_Hz must be greater than 0")

        component.import_setpoint_MW = import_mw
        component.export_setpoint_MW = export_mw
        component.reactive_setpoint_MVAR = reactive_mvar
        component.target_voltage_pu = voltage
        component.target_frequency_Hz = frequency

    def _find_setpoints(self, group: str, component_id: str, required: bool = True):
        current = next(
            (item for item in self.get_all()[group] if item["component_id"] == component_id),
            None,
        )
        if current is None and required:
            raise SetpointNotFoundError(f"Component not found: {component_id}")
        return current

    @staticmethod
    def _reject_unknown(values: Dict[str, Any], allowed) -> None:
        unknown = sorted(set(values) - allowed)
        if unknown:
            raise SetpointError(f"Unsupported setpoint fields: {', '.join(unknown)}")

    @staticmethod
    def _number(value: Any, field: str) -> float:
        if isinstance(value, bool):
            raise SetpointError(f"{field} must be a number")
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise SetpointError(f"{field} must be a number")
        if not math.isfinite(number):
            raise SetpointError(f"{field} must be a finite number")
        return number

    def _reactive_from_active_power(self, active_power_mw: float) -> float:
        return active_power_mw * math.tan(math.acos(self.plant_power_factor))
