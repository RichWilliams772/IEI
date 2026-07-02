from typing import Protocol

from ..models import SystemState


class MotorStartingHook(Protocol):
    def apply_motor_start(self, system_state: SystemState, motor_id: str) -> None:
        ...


class VfControlHook(Protocol):
    def apply_vf_control(self, system_state: SystemState) -> None:
        ...


class PlcIntegrationHook(Protocol):
    def publish_scan(self, system_state: SystemState) -> None:
        ...


class ScadaTagHook(Protocol):
    def export_tags(self, system_state: SystemState) -> dict:
        ...


class HarmonicsHook(Protocol):
    def estimate_harmonics(self, system_state: SystemState) -> dict:
        ...


class FaultCurrentHook(Protocol):
    def estimate_fault_current(self, system_state: SystemState, component_id: str) -> float:
        ...


class SynchronizationHook(Protocol):
    def check_sync(self, system_state: SystemState, source_id: str, generator_id: str) -> bool:
        ...
