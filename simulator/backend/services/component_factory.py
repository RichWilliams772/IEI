import math
from typing import List

from ..models import (
    AsyncGenerator,
    Breaker,
    Bus,
    ConsumerLoad,
    GSU,
    Load,
    Meter,
    Model,
    Source,
    SynchronousGenerator,
    SystemConfiguration,
    Transformer,
    TransmissionOwner,
)


class ComponentFactory:
    """Build a deterministic educational single-line model from configuration."""

    X_SPACING = 100
    GENERATION_VOLTAGE_KV = 13.8
    SERVICE_VOLTAGE_KV = 0.48

    @classmethod
    def build_model(cls, config: SystemConfiguration) -> Model:
        components: List = []
        next_x = cls.X_SPACING

        def position(y: int = 100):
            nonlocal next_x
            point = {"x": next_x, "y": y}
            next_x += cls.X_SPACING
            return point

        components.extend([
            Source(
                id="source-1",
                name="System Source",
                position=position(),
                voltage_rating="13.8 kV",
                voltage_default=cls.GENERATION_VOLTAGE_KV,
                voltage_db=cls.GENERATION_VOLTAGE_KV * (config.voltage_deadband_kv / config.base_system_voltage_kv),
                voltage_upper_limit=cls.GENERATION_VOLTAGE_KV * (config.voltage_upper_limit_kv / config.base_system_voltage_kv),
                voltage_lower_limit=cls.GENERATION_VOLTAGE_KV * (config.voltage_lower_limit_kv / config.base_system_voltage_kv),
                active_power_rating_MW=config.plant_mw_rating,
                reactive_power_capability_MVAR=config.plant_mw_rating * math.tan(math.acos(config.plant_power_factor)),
            ),
            Bus(
                id="bus-generation",
                name="Generation Bus",
                position=position(),
                voltage_rating="13.8 kV",
            ),
            Meter(
                id="meter-generation",
                name="Generation Meter",
                position=position(),
                voltage_rating="13.8 kV",
                frequency_default=config.system_frequency_hz,
                frequency_db=config.frequency_deadband_hz,
                frequency_upper_limit=config.frequency_upper_limit_hz,
                frequency_lower_limit=config.frequency_lower_limit_hz,
            ),
        ])

        sync_count = max(config.number_of_synchronous_generators, 1)
        per_generator_mw = config.plant_mw_rating / sync_count if config.plant_mw_rating > 0 else 0.0
        per_generator_mva = per_generator_mw / config.plant_power_factor if config.plant_power_factor > 0 else per_generator_mw
        per_generator_mva = max(per_generator_mva, 100.0)
        default_generator_mw = per_generator_mw * 0.25
        for index in range(1, config.number_of_synchronous_generators + 1):
            generator_id = f"sync-generator-{index}"
            components.append(
                SynchronousGenerator(
                    id=generator_id,
                    generator_id=generator_id,
                    name=f"Synchronous Generator {index}",
                    position=position(),
                    voltage_rating="13.8 kV",
                    rated_MVA=per_generator_mva,
                    rated_voltage_kV=cls.GENERATION_VOLTAGE_KV,
                    active_power_setpoint_MW=default_generator_mw,
                    reactive_power_setpoint_MVAR=0.0,
                    target_power_factor=config.plant_power_factor,
                    governor_enabled=True,
                    AVR_enabled=True,
                    operational_state="ONLINE",
                )
            )

        for index in range(1, config.number_of_asynchronous_generators + 1):
            generator_id = f"async-generator-{index}"
            components.append(
                AsyncGenerator(
                    id=generator_id,
                    generator_id=generator_id,
                    name=f"Asynchronous Generator {index}",
                    position=position(),
                    voltage_rating="13.8 kV",
                    power_rating=50_000.0,
                    rated_MVA=60.0,
                    rated_voltage_kV=cls.GENERATION_VOLTAGE_KV,
                    reactive_power_capability=20_000.0,
                    reactive_power_capability_MVAR=20.0,
                    reactive_power_setpoint_MVAR=0.0,
                    target_power_factor=0.95,
                    is_operational=False,
                    operational_state="OFFLINE",
                )
            )

        for index in range(1, config.number_of_gsus + 1):
            transformer_id = f"gsu-{index}"
            components.append(
                GSU(
                    id=transformer_id,
                    transformer_id=transformer_id,
                    name=f"Generator Step-Up Transformer {index}",
                    position=position(),
                    primary_voltage="13.8 kV",
                    secondary_voltage="138 kV",
                    primary_voltage_kV=cls.GENERATION_VOLTAGE_KV,
                    secondary_voltage_kV=config.base_system_voltage_kv,
                    rated_MVA=120.0,
                    impedance_percent=8.0,
                    number_of_tap_steps=config.oltc_number_of_steps,
                    default_tap_position=config.oltc_default_position,
                    percent_per_tap_step=config.oltc_percent_per_step,
                    tap_position=config.oltc_default_position,
                    operational_state="ONLINE",
                )
            )

        components.extend([
            Breaker(
                id="breaker-main",
                name="Main Breaker",
                position=position(),
                state=True,
            ),
            Bus(
                id="bus-transmission",
                name="Transmission Bus",
                position=position(),
                voltage_rating="138 kV",
            ),
            Meter(
                id="meter-transmission",
                name="Transmission Meter",
                position=position(),
                voltage_rating="138 kV",
                frequency_default=config.system_frequency_hz,
                frequency_db=config.frequency_deadband_hz,
                frequency_upper_limit=config.frequency_upper_limit_hz,
                frequency_lower_limit=config.frequency_lower_limit_hz,
            ),
        ])

        for index in range(1, config.number_of_transmission_owners + 1):
            owner_id = f"transmission-owner-{index}"
            components.append(
                TransmissionOwner(
                    id=owner_id,
                    owner_id=owner_id,
                    owner_name=f"Transmission Owner {index}",
                    name=f"Transmission Owner {index}",
                    position=position(),
                    voltage_rating="138 kV",
                    interconnection_voltage_kV=config.base_system_voltage_kv,
                    maximum_import_MW=500.0,
                    maximum_export_MW=500.0,
                    target_frequency_Hz=config.system_frequency_hz,
                    target_voltage_pu=1.0,
                    import_setpoint_MW=0.0,
                    export_setpoint_MW=config.plant_mw_rating * 0.5,
                    reactive_setpoint_MVAR=config.plant_mw_rating * 0.5 * math.tan(math.acos(config.plant_power_factor)),
                )
            )

        components.extend([
            Transformer(
                id="transformer-service",
                name="Station Service Transformer",
                position=position(),
                primary_voltage="138 kV",
                secondary_voltage="480 V",
                primary_voltage_kV=config.base_system_voltage_kv,
                secondary_voltage_kV=cls.SERVICE_VOLTAGE_KV,
                rated_MVA=max(config.plant_mw_rating * 2.0, 1.0),
            ),
            Breaker(
                id="breaker-load",
                name="Load Breaker",
                position=position(),
                state=True,
            ),
            Bus(
                id="bus-load",
                name="Load Bus",
                position=position(),
                voltage_rating="480 V",
            ),
            Meter(
                id="meter-load",
                name="Load Meter",
                position=position(),
                voltage_rating="480 V",
                frequency_default=config.system_frequency_hz,
                frequency_db=config.frequency_deadband_hz,
                frequency_upper_limit=config.frequency_upper_limit_hz,
                frequency_lower_limit=config.frequency_lower_limit_hz,
            ),
            Load(
                id="load-1",
                name="Load 100 kW",
                position=position(),
                power_rating=100.0,
                power_factor=0.9,
                voltage_rating="480 V",
            ),
            ConsumerLoad(
                id="consumer-load-1",
                name="Consumer Load 200 kW",
                position=position(),
                power_rating=200.0,
                power_factor=0.85,
                voltage_rating="480 V",
                expected_power=200.0,
            ),
        ])

        return Model(
            components=components,
            sampling_rate_ms=config.simulation_timestep_ms,
        )
