import json
import math
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from pydantic import ValidationError

from simulator.backend.models import (
    AsyncGenerator,
    Breaker,
    ConsumerLoad,
    GSU,
    Load,
    Meter,
    Source,
    SynchronousGenerator,
    SystemConfiguration,
    Transformer,
    TransmissionOwner,
)
from simulator.backend.models import OperatorAction, OperatorActionType
from simulator.backend.services.alarms import AlarmSystem
from simulator.backend.services.component_factory import ComponentFactory
from simulator.backend.services.config_loader import ConfigLoader
from simulator.backend.services.fault_injection import FaultInjectionSystem
from simulator.backend.services.model_loader import ModelLoader
from simulator.backend.services.operator import OperatorSystem
from simulator.backend.services.procedures import ProcedureSystem
from simulator.backend.services.setpoints import SetpointError, SetpointNotFoundError, SetpointService
from simulator.backend.services.simulator import Simulator, format_voltage_for_display


class TestElectricalSimulatorCore(unittest.TestCase):
    def setUp(self):
        self.model = ModelLoader.load_example_model()
        self.simulator = Simulator(self.model)
        self.simulator.simulate_step()

    def state(self, component_id):
        return self.simulator.get_system_state().components[component_id]

    def test_model_loading_uses_current_example_model(self):
        self.assertEqual(len(self.model.components), 12)
        self.assertEqual(sum(isinstance(c, Source) for c in self.model.components), 1)
        self.assertEqual(sum(isinstance(c, Transformer) for c in self.model.components), 1)
        self.assertEqual(sum(isinstance(c, Breaker) for c in self.model.components), 2)
        self.assertEqual(sum(isinstance(c, Load) for c in self.model.components), 1)
        self.assertEqual(sum(isinstance(c, ConsumerLoad) for c in self.model.components), 1)
        self.assertEqual(sum(isinstance(c, AsyncGenerator) for c in self.model.components), 1)
        self.assertEqual(sum(isinstance(c, Meter) for c in self.model.components), 2)

    def test_default_system_configuration_loads_requested_values(self):
        config = ConfigLoader.load_default()

        self.assertEqual(config.number_of_gsus, 1)
        self.assertEqual(config.number_of_synchronous_generators, 1)
        self.assertEqual(config.number_of_asynchronous_generators, 1)
        self.assertEqual(config.number_of_transmission_owners, 1)
        self.assertEqual(config.system_frequency_hz, 60.0)
        self.assertEqual(config.frequency_deadband_hz, 0.017)
        self.assertEqual(config.frequency_upper_limit_hz, 61.0)
        self.assertEqual(config.frequency_lower_limit_hz, 59.0)
        self.assertEqual(config.base_system_voltage_kv, 345.0)
        self.assertEqual(config.voltage_deadband_kv, 0.0)
        self.assertEqual(config.voltage_upper_limit_kv, 347.0)
        self.assertEqual(config.voltage_lower_limit_kv, 343.0)
        self.assertEqual(config.oltc_number_of_steps, 33)
        self.assertEqual(config.oltc_default_position, 0)
        self.assertEqual(config.oltc_percent_per_step, 0.625)
        self.assertEqual(config.plant_power_factor, 0.95)
        self.assertEqual(config.plant_mw_rating, 200.0)
        self.assertEqual(config.simulation_timestep_ms, 100)

    def test_system_configuration_accepts_count_boundaries(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "system_config.json"
            config_path.write_text(json.dumps({
                "number_of_gsus": 10,
                "number_of_synchronous_generators": 0,
                "number_of_asynchronous_generators": 10,
                "number_of_transmission_owners": 5,
                "system_frequency_hz": 60.0,
                "base_system_voltage_kv": 13.8,
                "simulation_timestep_ms": 100,
            }), encoding="utf-8")

            config = ConfigLoader.load(config_path)

        self.assertEqual(config.number_of_gsus, 10)
        self.assertEqual(config.number_of_synchronous_generators, 0)
        self.assertEqual(config.number_of_asynchronous_generators, 10)
        self.assertEqual(config.number_of_transmission_owners, 5)

    def test_system_configuration_accepts_zero_timestep_as_real_time(self):
        config = SystemConfiguration(simulation_timestep_ms=0)
        generated = ComponentFactory.build_model(config)

        self.assertEqual(config.simulation_timestep_ms, 0)
        self.assertEqual(generated.sampling_rate_ms, 0)

    def test_system_configuration_rejects_invalid_ranges(self):
        invalid_fields = {
            "number_of_gsus": 11,
            "number_of_synchronous_generators": -1,
            "number_of_asynchronous_generators": 11,
            "number_of_transmission_owners": 0,
            "system_frequency_hz": 0,
            "frequency_deadband_hz": -0.01,
            "frequency_upper_limit_hz": 0,
            "frequency_lower_limit_hz": 0,
            "base_system_voltage_kv": 0,
            "voltage_deadband_kv": -0.01,
            "voltage_upper_limit_kv": 0,
            "voltage_lower_limit_kv": 0,
            "oltc_number_of_steps": 0,
            "oltc_default_position": 99,
            "oltc_percent_per_step": 0,
            "plant_power_factor": 0,
            "plant_mw_rating": -1,
            "simulation_timestep_ms": -1,
        }
        valid_config = {
            "number_of_gsus": 1,
            "number_of_synchronous_generators": 1,
            "number_of_asynchronous_generators": 1,
            "number_of_transmission_owners": 1,
            "system_frequency_hz": 60.0,
            "base_system_voltage_kv": 13.8,
            "simulation_timestep_ms": 100,
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            for field, invalid_value in invalid_fields.items():
                config_path = Path(temp_dir) / f"{field}.json"
                data = dict(valid_config)
                data[field] = invalid_value
                config_path.write_text(json.dumps(data), encoding="utf-8")

                with self.subTest(field=field), self.assertRaises(ValidationError):
                    ConfigLoader.load(config_path)

    def test_system_configuration_rejects_unknown_fields(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "system_config.json"
            data = json.loads(ConfigLoader.DEFAULT_PATH.read_text(encoding="utf-8"))
            data["unsupported_setting"] = True
            config_path.write_text(json.dumps(data), encoding="utf-8")

            with self.assertRaises(ValidationError):
                ConfigLoader.load(config_path)

    def test_system_configuration_save_round_trip(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "system_config.json"
            expected = SystemConfiguration(
                number_of_gsus=2,
                number_of_synchronous_generators=3,
                number_of_asynchronous_generators=0,
                number_of_transmission_owners=2,
                system_frequency_hz=59.9,
                base_system_voltage_kv=13.7,
                simulation_timestep_ms=250,
            )

            saved_path = ConfigLoader.save(expected, config_path)
            loaded = ConfigLoader.load(saved_path)

        self.assertEqual(loaded, expected)

    def test_component_factory_generates_configured_counts_and_unique_ids(self):
        config = SystemConfiguration(
            number_of_gsus=2,
            number_of_synchronous_generators=3,
            number_of_asynchronous_generators=2,
            number_of_transmission_owners=2,
        )

        generated = ComponentFactory.build_model(config)
        component_ids = [component.id for component in generated.components]

        self.assertEqual(sum(isinstance(c, GSU) for c in generated.components), 2)
        self.assertEqual(sum(isinstance(c, SynchronousGenerator) for c in generated.components), 3)
        self.assertEqual(sum(isinstance(c, AsyncGenerator) for c in generated.components), 2)
        self.assertEqual(sum(isinstance(c, TransmissionOwner) for c in generated.components), 2)
        self.assertEqual(sum(isinstance(c, Breaker) for c in generated.components), 2)
        self.assertEqual(sum(isinstance(c, Meter) for c in generated.components), 3)
        self.assertEqual(len(generated.components), 21)
        self.assertEqual(len(component_ids), len(set(component_ids)))
        self.assertEqual(
            [c.id for c in generated.components if isinstance(c, SynchronousGenerator)],
            ["sync-generator-1", "sync-generator-2", "sync-generator-3"],
        )
        self.assertEqual(
            [c.id for c in generated.components if isinstance(c, GSU)],
            ["gsu-1", "gsu-2"],
        )

    def test_generated_components_include_required_phase_two_fields(self):
        generated = ComponentFactory.build_model(SystemConfiguration())
        synchronous = next(c for c in generated.components if isinstance(c, SynchronousGenerator))
        asynchronous = next(c for c in generated.components if isinstance(c, AsyncGenerator))
        gsu = next(c for c in generated.components if isinstance(c, GSU))
        owner = next(c for c in generated.components if isinstance(c, TransmissionOwner))

        self.assertEqual(synchronous.generator_id, synchronous.id)
        self.assertGreater(synchronous.rated_MVA, 0)
        self.assertTrue(synchronous.governor_enabled)
        self.assertTrue(synchronous.AVR_enabled)
        self.assertEqual(asynchronous.generator_id, asynchronous.id)
        self.assertGreater(asynchronous.reactive_power_capability_MVAR, 0)
        self.assertEqual(gsu.transformer_id, gsu.id)
        self.assertEqual(gsu.primary_voltage_kV, 13.8)
        self.assertEqual(gsu.secondary_voltage_kV, 13.8)
        self.assertEqual(gsu.number_of_tap_steps, 33)
        self.assertEqual(gsu.default_tap_position, 0)
        self.assertEqual(gsu.percent_per_tap_step, 0.625)
        self.assertEqual(gsu.tap_position, 0)
        self.assertEqual(owner.owner_id, owner.id)
        self.assertEqual(owner.target_frequency_Hz, 60.0)
        self.assertEqual(owner.import_setpoint_MW, 0.0)
        self.assertEqual(owner.export_setpoint_MW, 25.0)
        self.assertAlmostEqual(owner.reactive_setpoint_MVAR, 8.2171, places=3)
        self.assertEqual(generated.sampling_rate_ms, 100)

    def test_setpoint_service_updates_supported_equipment(self):
        generated = ComponentFactory.build_model(SystemConfiguration())
        service = SetpointService(generated, SystemConfiguration())

        service.update("sync-generator-1", {
            "MW_output": 60,
            "MVAR_output": 20,
        })
        service.update("async-generator-1", {
            "reactive_support_MVAR": -10,
        })
        service.update("transmission-owner-1", {
            "active_power_MW": 125,
            "reactive_power_MVAR": 30,
            "voltage_target_pu": 1.02,
            "frequency_target_Hz": 60.1,
        })
        service.update("system", {
            "frequency_target_Hz": 59.9,
            "voltage_target_kV": 13.7,
        })

        setpoints = service.get_all()
        self.assertEqual(setpoints["synchronous_generators"][0]["MW_output"], 60)
        self.assertNotIn("power_factor", setpoints["synchronous_generators"][0])
        self.assertEqual(setpoints["asynchronous_generators"][0]["reactive_support_MVAR"], -10)
        self.assertNotIn("power_factor", setpoints["asynchronous_generators"][0])
        self.assertEqual(setpoints["transmission_owners"][0]["import_MW"], 0)
        self.assertEqual(setpoints["transmission_owners"][0]["export_MW"], 125)
        self.assertEqual(setpoints["transmission_owners"][0]["active_power_MW"], 125)
        self.assertAlmostEqual(setpoints["transmission_owners"][0]["reactive_power_MVAR"], 41.0855, places=3)
        self.assertEqual(setpoints["system"]["frequency_target_Hz"], 59.9)

    def test_setpoint_service_rejects_invalid_ids_ratings_and_power_factor_setpoints(self):
        generated = ComponentFactory.build_model(SystemConfiguration())
        service = SetpointService(generated, SystemConfiguration())

        with self.assertRaises(SetpointNotFoundError):
            service.update("missing-generator", {"MW_output": 10})
        with self.assertRaises(SetpointError):
            service.update("sync-generator-1", {"MW_output": 100, "MVAR_output": 50})
        with self.assertRaises(SetpointError):
            service.update("async-generator-1", {"reactive_support_MVAR": 21})
        with self.assertRaises(SetpointError):
            service.update("transmission-owner-1", {"import_MW": 501})
        with self.assertRaises(SetpointError):
            service.update("sync-generator-1", {"power_factor": 0.95})
        with self.assertRaises(SetpointError):
            service.update("async-generator-1", {"power_factor": 0.95})
        with self.assertRaises(SetpointError):
            service.update("breaker-main", {"MW_output": 1})

    def generated_simulator(self):
        config = SystemConfiguration()
        model = ComponentFactory.build_model(config)
        setpoints = SetpointService(model, config)
        simulator = Simulator(model, setpoint_service=setpoints)
        return simulator, setpoints

    def test_generated_simulation_uses_voltage_and_frequency_targets(self):
        simulator, setpoints = self.generated_simulator()
        setpoints.update("system", {
            "frequency_target_Hz": 60.0,
            "voltage_target_kV": 13.75,
        })
        setpoints.update("transmission-owner-1", {"active_power_MW": 0, "export_MW": 0})

        state = simulator.simulate_step()

        self.assertGreater(state.frequency, 60.0)
        self.assertLess(state.frequency, 60.5)
        self.assertGreater(state.components["source-1"]["voltage"], 13.74)
        self.assertLess(state.components["source-1"]["voltage"], 13.75)
        self.assertGreater(state.components["gsu-1"]["voltage"], 13.74)
        self.assertLess(state.components["gsu-1"]["voltage"], 13.75)
        self.assertGreater(state.components["meter-load"]["voltage"], 0.478)
        self.assertLess(state.components["meter-load"]["voltage"], 0.479)
        self.assertAlmostEqual(state.components["meter-load"]["frequency"], 60.017)

    def test_generated_voltage_propagation_stays_physically_reasonable(self):
        config = SystemConfiguration(
            base_system_voltage_kv=345.0,
            voltage_lower_limit_kv=343.0,
            voltage_upper_limit_kv=347.0,
        )
        model = ComponentFactory.build_model(config)
        simulator = Simulator(model, setpoint_service=SetpointService(model, config))

        state = simulator.simulate_step()

        self.assertAlmostEqual(state.components["gsu-1"]["voltage"], 345.0, delta=2.0)
        self.assertAlmostEqual(state.components["transformer-service"]["voltage"], 0.48, delta=0.01)
        self.assertAlmostEqual(state.components["bus-load"]["voltage"], 0.48, delta=0.01)
        self.assertEqual(format_voltage_for_display(0.48), "480 V")
        for component_id, point in state.components.items():
            if point.get("energized") and point.get("type") in ("bus", "gsu", "transformer", "meter", "load", "consumer_load", "transmission_owner"):
                self.assertLess(point["voltage"], 400.0, component_id)

    def test_active_power_frequency_droop_uses_configured_limits(self):
        config = SystemConfiguration(
            system_frequency_hz=60.0,
            frequency_deadband_hz=0.1,
            frequency_lower_limit_hz=59.0,
            frequency_upper_limit_hz=61.0,
            plant_mw_rating=200.0,
        )
        model = ComponentFactory.build_model(config)
        setpoints = SetpointService(model, config)
        simulator = Simulator(model, setpoint_service=setpoints)

        setpoints.update("transmission-owner-1", {"active_power_MW": 150.3})
        controlled_demand = simulator.simulate_step()
        self.assertLess(controlled_demand.frequency, 60.0)
        self.assertGreater(controlled_demand.daily_profile["frequency_control_effort"], 0.0)
        for _ in range(40):
            controlled_demand = simulator.simulate_step()
        self.assertLess(controlled_demand.frequency, 60.0)
        self.assertGreater(controlled_demand.frequency, 60.0 - config.frequency_deadband_hz)
        self.assertAlmostEqual(controlled_demand.daily_profile["frequency_control_effort"], 0.0)

        setpoints.update("transmission-owner-1", {"active_power_MW": 49.7})
        nominal = simulator.simulate_step()
        self.assertGreater(nominal.frequency, 60.0)
        for _ in range(60):
            nominal = simulator.simulate_step()
        self.assertGreater(nominal.frequency, 60.0)
        self.assertLess(nominal.frequency, 60.0 + config.frequency_deadband_hz + 0.005)
        self.assertAlmostEqual(nominal.daily_profile["frequency_control_effort"], 0.0)

        setpoints.update("transmission-owner-1", {"active_power_MW": 449.7})
        high_demand = simulator.simulate_step()
        self.assertAlmostEqual(high_demand.frequency, 59.0)
        self.assertAlmostEqual(high_demand.daily_profile["frequency_control_effort"], 1.0)

    def test_reactive_power_voltage_control_uses_configured_limits(self):
        config = SystemConfiguration(
            base_system_voltage_kv=345.0,
            voltage_lower_limit_kv=343.0,
            voltage_upper_limit_kv=347.0,
            plant_mw_rating=200.0,
            plant_power_factor=0.95,
        )
        model = ComponentFactory.build_model(config)
        setpoints = SetpointService(model, config)
        simulator = Simulator(model, setpoint_service=setpoints)

        setpoints.update("transmission-owner-1", {"active_power_MW": 0, "export_MW": 0})
        nominal = simulator.simulate_step()
        self.assertGreater(nominal.components["source-1"]["voltage"], 13.799)
        self.assertLess(nominal.components["source-1"]["voltage"], 13.8)
        self.assertAlmostEqual(nominal.daily_profile["voltage_control_effort"], 0.0)

        owner = next(c for c in model.components if isinstance(c, TransmissionOwner))
        owner.reactive_setpoint_MVAR = 2 * config.plant_mw_rating * math.tan(math.acos(config.plant_power_factor))
        reactive_demand = simulator.simulate_step()
        self.assertAlmostEqual(reactive_demand.components["gsu-1"]["voltage"], 343.0, places=0)
        self.assertAlmostEqual(reactive_demand.daily_profile["voltage_control_effort"], 1.0)

        owner.reactive_setpoint_MVAR = -2 * config.plant_mw_rating * math.tan(math.acos(config.plant_power_factor))
        reactive_support = simulator.simulate_step()
        self.assertAlmostEqual(reactive_support.components["gsu-1"]["voltage"], 347.0, delta=0.01)
        self.assertAlmostEqual(reactive_support.daily_profile["voltage_control_effort"], 1.0, delta=0.01)

    def test_generated_generator_math_uses_mw_and_mvar_setpoints(self):
        simulator, setpoints = self.generated_simulator()
        setpoints.update("sync-generator-1", {
            "MW_output": 60,
            "MVAR_output": 20,
        })
        generator_model = next(c for c in simulator.model.components if isinstance(c, SynchronousGenerator))
        generator_model.governor_enabled = False
        generator_model.AVR_enabled = False

        state = simulator.simulate_step()
        generator = state.components["sync-generator-1"]
        generation_meter = state.components["meter-generation"]

        self.assertAlmostEqual(generator["real_power"], 60000.0)
        self.assertAlmostEqual(generator["reactive_power"], 20000.0)
        self.assertAlmostEqual(generator["apparent_power"], 63245.55, places=1)
        self.assertAlmostEqual(generator["power_factor"], 0.948683, places=5)
        self.assertAlmostEqual(generation_meter["real_power"], generator["real_power"])
        self.assertAlmostEqual(generation_meter["reactive_power"], generator["reactive_power"])

    def test_generated_async_and_transmission_setpoints_affect_state(self):
        simulator, setpoints = self.generated_simulator()
        setpoints.update("async-generator-1", {
            "reactive_support_MVAR": 10,
        })
        setpoints.update("transmission-owner-1", {
            "import_MW": 25,
            "export_MW": 0,
            "reactive_power_MVAR": 5,
            "voltage_target_pu": 1.02,
            "frequency_target_Hz": 60.1,
        })
        self.assertTrue(simulator.update_async_generator_state("async-generator-1", True))

        state = simulator.simulate_step()
        asynchronous = state.components["async-generator-1"]
        owner = state.components["transmission-owner-1"]
        transmission_meter = state.components["meter-transmission"]

        self.assertAlmostEqual(asynchronous["real_power"], 50000.0)
        self.assertAlmostEqual(asynchronous["reactive_power"], 10000.0)
        self.assertAlmostEqual(asynchronous["apparent_power"], 50990.2, places=1)
        self.assertAlmostEqual(asynchronous["power_factor"], 0.980581, places=5)
        self.assertAlmostEqual(owner["real_power"], 25000.0)
        self.assertAlmostEqual(owner["reactive_power"], 8217.1, places=1)
        self.assertGreater(owner["voltage"], 14.0)
        self.assertLess(owner["voltage"], 14.2)
        self.assertAlmostEqual(owner["frequency"], 60.5)
        self.assertAlmostEqual(transmission_meter["real_power"], 25000.0)

    def test_generated_power_balance_and_meter_vector_math(self):
        simulator, setpoints = self.generated_simulator()
        setpoints.update("sync-generator-1", {
            "MW_output": 60,
            "MVAR_output": 20,
        })
        generator_model = next(c for c in simulator.model.components if isinstance(c, SynchronousGenerator))
        generator_model.governor_enabled = False
        generator_model.AVR_enabled = False
        setpoints.update("transmission-owner-1", {
            "import_MW": 10,
            "export_MW": 0,
        })

        state = simulator.simulate_step()
        balance = state.power_balance
        load_meter = state.components["meter-load"]
        transmission_meter = state.components["meter-transmission"]

        self.assertAlmostEqual(balance["generation_MW"], 60.0)
        self.assertAlmostEqual(balance["load_MW"], 0.3)
        self.assertAlmostEqual(balance["import_MW"], 10.0)
        self.assertAlmostEqual(balance["net_MW"], 69.7)
        self.assertAlmostEqual(balance["net_MVAR"], 20.0 - balance["load_MVAR"], places=5)
        self.assertGreater(balance["power_factor"], 0)
        self.assertLess(balance["power_factor"], 1)
        self.assertIn("net_power_factor", balance)
        self.assertIn("plant_power_factor_target", balance)
        self.assertAlmostEqual(balance["plant_power_factor_target"], transmission_meter["power_factor"])
        self.assertAlmostEqual(
            balance["net_MVA"],
            (balance["net_MW"] ** 2 + balance["net_MVAR"] ** 2) ** 0.5,
        )
        self.assertAlmostEqual(load_meter["apparent_power"], 345.9989, places=3)
        self.assertAlmostEqual(
            load_meter["power_factor"],
            load_meter["real_power"] / load_meter["apparent_power"],
        )
        self.assertNotAlmostEqual(load_meter["power_factor"], transmission_meter["power_factor"], places=2)

    def test_daily_profile_scales_load_over_simulated_day(self):
        simulator, _ = self.generated_simulator()
        simulator.configure_daily_profile(True, duration_seconds=120)
        simulator.daily_profile_started_at = time.time() - 30

        state = simulator.simulate_step()

        self.assertTrue(state.daily_profile["enabled"])
        self.assertAlmostEqual(state.daily_profile["simulated_hour"], 6.0, delta=0.1)
        self.assertGreater(state.components["consumer-load-1"]["real_power"], 0)
        self.assertNotEqual(state.components["consumer-load-1"]["real_power"], 200.0)
        self.assertNotEqual(state.components["transmission-owner-1"]["import_MW"], 25.0)
        self.assertIn("MW_mismatch", state.daily_profile)
        self.assertIn("MVAR_mismatch", state.daily_profile)

    def test_transformer_step_down_and_step_up_math(self):
        step_down = Transformer(
            id="step-down",
            name="Step Down",
            position={"x": 0, "y": 0},
            primary_voltage="13.8 kV",
            secondary_voltage="480 V",
            primary_voltage_kV=13.8,
            secondary_voltage_kV=0.48,
        )
        step_up = Transformer(
            id="step-up",
            name="Step Up",
            position={"x": 0, "y": 0},
            primary_voltage="480 V",
            secondary_voltage="13.8 kV",
            primary_voltage_kV=0.48,
            secondary_voltage_kV=13.8,
        )
        gsu = Transformer(
            id="gsu-test",
            name="GSU Test",
            position={"x": 0, "y": 0},
            primary_voltage="13.8 kV",
            secondary_voltage="138 kV",
            primary_voltage_kV=13.8,
            secondary_voltage_kV=345.0,
        )
        step_down_transmission = Transformer(
            id="transmission-step-down",
            name="Transmission Step Down",
            position={"x": 0, "y": 0},
            primary_voltage="138 kV",
            secondary_voltage="13.8 kV",
            primary_voltage_kV=345.0,
            secondary_voltage_kV=13.8,
        )

        self.assertAlmostEqual(self.simulator._calculate_transformer_voltage(gsu, 13.8), 345.0)
        self.assertAlmostEqual(self.simulator._calculate_transformer_voltage(step_down_transmission, 345.0), 13.8)
        self.assertAlmostEqual(self.simulator._calculate_transformer_voltage(step_down, 13.8), 0.48)
        self.assertAlmostEqual(self.simulator._calculate_transformer_voltage(step_up, 0.48), 13.8)

    def test_oltc_tap_position_changes_gsu_voltage(self):
        config = SystemConfiguration(
            base_system_voltage_kv=345.0,
            voltage_lower_limit_kv=343.0,
            voltage_upper_limit_kv=347.0,
            oltc_number_of_steps=33,
            oltc_default_position=2,
            oltc_percent_per_step=0.625,
        )
        model = ComponentFactory.build_model(config)
        simulator = Simulator(model, setpoint_service=SetpointService(model, config))
        gsu = next(c for c in model.components if isinstance(c, GSU))

        output_voltage = simulator._calculate_transformer_voltage(gsu, 13.8)

        self.assertAlmostEqual(output_voltage, 345.0 * 1.0125)

    def test_opening_main_breaker_de_energizes_everything_downstream(self):
        self.assertTrue(self.simulator.update_breaker_state("breaker-main", False))
        self.simulator.simulate_step()

        self.assertTrue(self.state("source-1")["energized"])
        self.assertTrue(self.state("bus-main")["energized"])
        self.assertTrue(self.state("meter-main")["energized"])
        self.assertFalse(self.state("bus-load")["energized"])
        self.assertFalse(self.state("breaker-load")["energized"])
        self.assertFalse(self.state("load-panel")["energized"])
        self.assertFalse(self.state("load-1")["energized"])
        self.assertFalse(self.state("consumer-load-1")["energized"])
        self.assertFalse(self.state("meter-load")["energized"])

    def test_opening_load_breaker_de_energizes_only_load_side(self):
        self.assertTrue(self.simulator.update_breaker_state("breaker-load", False))
        self.simulator.simulate_step()

        self.assertTrue(self.state("breaker-main")["energized"])
        self.assertTrue(self.state("bus-load")["energized"])
        self.assertFalse(self.state("load-panel")["energized"])
        self.assertFalse(self.state("load-1")["energized"])
        self.assertFalse(self.state("consumer-load-1")["energized"])
        self.assertFalse(self.state("meter-load")["energized"])
        self.assertTrue(self.state("meter-main")["energized"])

    def test_closing_breakers_restores_voltage_when_upstream_is_energized(self):
        self.simulator.update_breaker_state("breaker-main", False)
        self.simulator.update_breaker_state("breaker-load", False)
        self.simulator.simulate_step()
        self.assertFalse(self.state("load-1")["energized"])

        self.simulator.update_breaker_state("breaker-main", True)
        self.simulator.update_breaker_state("breaker-load", True)
        self.simulator.simulate_step()

        self.assertTrue(self.state("load-1")["energized"])
        self.assertAlmostEqual(self.state("load-1")["voltage"], 0.48, places=2)

    def test_meter_readings_include_basic_power_values(self):
        load_meter = self.state("meter-load")

        self.assertTrue(load_meter["energized"])
        self.assertAlmostEqual(load_meter["voltage"], 0.48, places=2)
        self.assertGreater(load_meter["current"], 0)
        self.assertAlmostEqual(load_meter["real_power"], 300, places=1)
        self.assertGreater(load_meter["reactive_power"], 0)
        self.assertGreater(load_meter["apparent_power"], load_meter["real_power"])
        self.assertGreater(load_meter["power_factor"], 0)
        self.assertLessEqual(load_meter["power_factor"], 1)
        self.assertAlmostEqual(load_meter["frequency"], 60, places=1)

    def test_invalid_ids_return_false_in_service(self):
        self.assertFalse(self.simulator.update_breaker_state("missing-breaker", False))
        self.assertFalse(self.simulator.update_consumer_load_draw("missing-load", True))
        self.assertFalse(self.simulator.update_async_generator_state("missing-generator", True))

    def test_default_scenario_loads_protection_and_events(self):
        scenario = ModelLoader.load_default_scenario()

        self.assertEqual(scenario.id, "default-training")
        self.assertEqual(len(scenario.components), 12)
        self.assertEqual(len(scenario.protection), 6)
        self.assertEqual(len(scenario.events), 0)

    def test_scheduled_load_event_can_drive_overcurrent_relay_trip(self):
        scenario = ModelLoader.load_named_scenario("overcurrent_relay_trips_load_breaker")
        simulator = Simulator(
            ModelLoader.load_example_model(),
            protection=scenario.protection,
            events=scenario.events,
            scenario_id=scenario.id,
        )
        simulator.start_time -= 6

        for _ in range(160):
            simulator.simulate_step()
            time.sleep(0.016)

        breaker = simulator.get_system_state().components["breaker-load"]
        relays = simulator.get_system_state().relays
        self.assertTrue(relays["relay-51-load"]["tripped"] or relays["relay-50-load"]["tripped"])
        self.assertFalse(breaker["state"])

    def test_fault_injections_are_opt_in_and_clearable(self):
        faults = FaultInjectionSystem()
        self.simulator.simulate_step()
        baseline = self.state("consumer-load-1")

        self.assertEqual(faults.list(), [])
        self.assertEqual(self.simulator.get_system_state().fault_injections, [])
        self.assertAlmostEqual(baseline["actual_power"], 200.0)

        injection = faults.inject(self.simulator, "load_multiplier", "consumer-load-1", multiplier=2.0)
        self.simulator.simulate_step()
        faulted = self.state("consumer-load-1")

        self.assertEqual(injection["id"], "load_multiplier:consumer-load-1")
        self.assertEqual(len(self.simulator.get_system_state().fault_injections), 1)
        self.assertAlmostEqual(faulted["actual_power"], 400.0)
        self.assertTrue(faulted["unexpected_draw_active"])

        faults.clear(self.simulator)
        self.simulator.simulate_step()
        restored = self.state("consumer-load-1")

        self.assertEqual(self.simulator.get_system_state().fault_injections, [])
        self.assertAlmostEqual(restored["actual_power"], 200.0)
        self.assertFalse(restored["unexpected_draw_active"])

    def test_source_sag_fault_changes_voltage_and_clears(self):
        faults = FaultInjectionSystem()
        baseline_voltage = self.state("source-1")["voltage"]

        faults.inject(self.simulator, "source_voltage_sag", "source-1", multiplier=0.95)
        self.simulator.simulate_step()
        sagged = self.state("source-1")

        self.assertAlmostEqual(sagged["voltage"], baseline_voltage * 0.95, places=3)
        self.assertAlmostEqual(sagged["voltage_sag_multiplier"], 0.95)

        faults.clear(self.simulator)
        self.simulator.simulate_step()
        restored = self.state("source-1")

        self.assertAlmostEqual(restored["voltage"], baseline_voltage, places=3)
        self.assertAlmostEqual(restored["voltage_sag_multiplier"], 1.0)

    def test_alarm_system_acknowledges_and_auto_resets(self):
        alarm_system = AlarmSystem()
        self.simulator.update_breaker_state("breaker-main", False)
        self.simulator.simulate_step()
        alarm_system.evaluate(self.simulator)

        alarms = alarm_system.list_alarms()
        self.assertTrue(any(alarm["component"] == "breaker-main" for alarm in alarms))
        alarm_id = alarms[0]["id"]
        self.assertTrue(alarm_system.acknowledge(alarm_id))
        self.assertTrue(alarm_system.alarms[alarm_id]["acknowledged"])

        self.simulator.update_breaker_state("breaker-main", True)
        self.simulator.simulate_step()
        alarm_system.evaluate(self.simulator)
        self.assertNotIn(alarm_id, alarm_system.alarms)

    def test_operator_log_records_actions(self):
        operator_system = OperatorSystem()
        action = OperatorAction(action=OperatorActionType.OPEN_BREAKER, component="breaker-main")

        entry = operator_system.log_action(action, True)

        self.assertEqual(entry["action"], OperatorActionType.OPEN_BREAKER)
        self.assertTrue(entry["success"])

    def test_procedures_are_available(self):
        procedures = ProcedureSystem().list_procedures()
        self.assertGreaterEqual(len(procedures), 5)
        self.assertIn("steps", procedures[0])

    def test_equipment_wear_injection_raises_warning_alarm(self):
        faults = FaultInjectionSystem()
        alarm_system = AlarmSystem()

        faults.inject(self.simulator, "equipment_wear", "breaker-main", value=85)
        self.simulator.simulate_step()
        alarm_system.evaluate(self.simulator)

        breaker = self.state("breaker-main")
        self.assertAlmostEqual(breaker["wear_percent"], 85, delta=0.001)
        self.assertTrue(any(alarm["id"] == "equipment-wear:breaker-main" for alarm in alarm_system.list_alarms()))

    def test_equipment_wear_injection_clears_to_previous_runtime_value(self):
        faults = FaultInjectionSystem()
        breaker = next(component for component in self.model.components if component.id == "breaker-main")
        breaker.wear_percent = 12.0

        faults.inject(self.simulator, "equipment_wear", "breaker-main", value=85)
        self.simulator.simulate_step()
        self.assertAlmostEqual(self.state("breaker-main")["wear_percent"], 85, delta=0.001)

        faults.clear(self.simulator, "equipment_wear:breaker-main")
        self.simulator.simulate_step()

        self.assertAlmostEqual(self.state("breaker-main")["wear_percent"], 12.0, delta=0.001)

    def test_critical_equipment_wear_raises_critical_alarm(self):
        faults = FaultInjectionSystem()
        alarm_system = AlarmSystem()

        faults.inject(self.simulator, "equipment_wear", "breaker-main", value=96)
        self.simulator.simulate_step()
        alarm_system.evaluate(self.simulator)

        alarms = alarm_system.list_alarms()
        self.assertTrue(any(alarm["id"] == "equipment-wear-critical:breaker-main" for alarm in alarms))
        self.assertFalse(any(alarm["id"] == "equipment-wear:breaker-main" for alarm in alarms))

    def test_overloaded_transformer_accumulates_wear(self):
        transformer = next(component for component in self.model.components if component.id == "transformer-t1")
        transformer.rated_MVA = 0.1

        self.simulator.simulate_step()
        worn = self.state("transformer-t1")

        self.assertGreater(worn["wear_percent"], 0.0)
        self.assertEqual(worn["wear_reason"], "Transformer overload")
        self.assertGreater(worn["wear_rate"], 0.001)

    def test_load_above_rating_accumulates_wear(self):
        faults = FaultInjectionSystem()

        faults.inject(self.simulator, "load_multiplier", "consumer-load-1", multiplier=2.0)
        self.simulator.simulate_step()
        load = self.state("consumer-load-1")

        self.assertGreater(load["wear_percent"], 0.0)
        self.assertEqual(load["wear_reason"], "Load above rating")

    def test_failed_breaker_accumulates_wear(self):
        faults = FaultInjectionSystem()

        faults.inject(self.simulator, "breaker_failure", "breaker-main")
        self.simulator.simulate_step()
        breaker = self.state("breaker-main")

        self.assertGreater(breaker["wear_percent"], 0.0)
        self.assertEqual(breaker["wear_reason"], "Breaker failed operation")

    def test_breaker_operations_add_wear(self):
        before = self.state("breaker-main")["wear_percent"]

        self.simulator.update_breaker_state("breaker-main", False)
        self.simulator.simulate_step()
        after_open = self.state("breaker-main")["wear_percent"]

        self.assertGreater(after_open, before)
        self.assertEqual(self.state("breaker-main")["wear_reason"], "Breaker tripped")

    def test_transformer_derating_warns_without_changing_voltage_ratio(self):
        faults = FaultInjectionSystem()
        alarm_system = AlarmSystem()
        transformer = next(component for component in self.model.components if component.id == "transformer-t1")
        transformer.rated_MVA = 0.1

        baseline_voltage = self.state("transformer-t1")["voltage"]
        faults.inject(self.simulator, "transformer_derating", "transformer-t1", value=99)
        self.simulator.simulate_step()
        alarm_system.evaluate(self.simulator)
        derated = self.state("transformer-t1")

        self.assertAlmostEqual(derated["voltage"], baseline_voltage, places=3)
        self.assertTrue(derated["overloaded"])
        self.assertTrue(any(alarm["id"] == "overload:transformer-t1" for alarm in alarm_system.list_alarms()))

    def test_generator_trip_marks_equipment_tripped(self):
        faults = FaultInjectionSystem()

        faults.inject(self.simulator, "generator_trip", "async-generator-1")
        self.simulator.simulate_step()
        generator = self.state("async-generator-1")

        self.assertEqual(generator["operational_state"], "TRIPPED")
        self.assertEqual(generator["equipment_state"], "TRIPPED")


class TestElectricalSimulatorApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = 8031
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.original_system_config = ConfigLoader.load_default()
        cls.server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "simulator.backend.api:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(cls.port),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                cls.request("GET", "/health")
                return
            except Exception:
                time.sleep(0.2)
        cls.tearDownClass()
        raise RuntimeError("API server did not start")

    @classmethod
    def tearDownClass(cls):
        original_config = getattr(cls, "original_system_config", None)
        if original_config is not None:
            ConfigLoader.save(original_config)
        server = getattr(cls, "server", None)
        if server and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()

    @classmethod
    def request(cls, method, path):
        request = Request(f"{cls.base_url}{path}", method=method)
        try:
            with urlopen(request, timeout=5) as response:
                body = response.read().decode("utf-8")
                content_type = response.headers.get("content-type", "")
                if "application/json" in content_type:
                    return response.status, json.loads(body)
                return response.status, body
        except HTTPError as error:
            return error.code, error.read().decode("utf-8")

    @classmethod
    def request_json(cls, method, path, payload):
        body = json.dumps(payload).encode("utf-8")
        request = Request(
            f"{cls.base_url}{path}",
            data=body,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=5) as response:
                text = response.read().decode("utf-8")
                return response.status, json.loads(text)
        except HTTPError as error:
            return error.code, error.read().decode("utf-8")

    def test_dashboard_and_state_endpoints_load(self):
        status, page = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Electrical Diagram Simulator", page)
        self.assertEqual(page.count('<section class="panel">'), 2)
        self.assertIn("relationships-grid", page)
        self.assertIn("Plant Requirements", page)
        self.assertIn("config-form", page)
        self.assertIn("<h3>Frequency</h3>", page)
        self.assertIn("<h3>Voltage</h3>", page)
        self.assertIn("<h3>OLTC</h3>", page)
        self.assertIn("<h3>Power Rating</h3>", page)
        self.assertIn("Deadband (Hz)", page)
        self.assertIn("Derived KVAr Rating", page)
        self.assertIn("Simulation Settings", page)
        self.assertIn("Load MW", page)
        self.assertIn("Required MVAR", page)
        self.assertIn("Simulation Step (ms)", page)
        self.assertIn("Fault Injection", page)
        self.assertIn('id="fault-type"', page)
        self.assertIn('id="fault-target"', page)
        self.assertIn('id="inject-fault-button"', page)
        self.assertIn('id="clear-selected-fault-button"', page)
        self.assertIn('id="clear-all-faults-button"', page)
        self.assertIn('id="fault-list"', page)
        self.assertIn("Equipment Wear", page)
        self.assertIn('id="wear-list"', page)
        self.assertIn("Active Power-Frequency Relationship", page)
        self.assertIn("Reactive Power-Voltage Relationship", page)
        self.assertIn("Load bus", page)
        self.assertIn("setpoint-rows", page)

        model_status, model = self.request("GET", "/api/model")
        state_status, state = self.request("GET", "/api/state")
        self.assertEqual(model_status, 200)
        self.assertEqual(state_status, 200)
        self.assertEqual(len(model["components"]), 16)
        self.assertEqual(model["sampling_rate_ms"], 100)
        self.assertIn("components", state)

    def test_api_model_exposes_generated_equipment(self):
        status, model = self.request("GET", "/api/model")
        self.assertEqual(status, 200)

        components = {component["id"]: component for component in model["components"]}
        self.assertEqual(components["sync-generator-1"]["generator_id"], "sync-generator-1")
        self.assertEqual(components["async-generator-1"]["generator_id"], "async-generator-1")
        self.assertEqual(components["gsu-1"]["transformer_id"], "gsu-1")
        self.assertEqual(components["transmission-owner-1"]["owner_id"], "transmission-owner-1")

    def test_configuration_api_persists_and_regenerates_model(self):
        original = self.original_system_config.model_dump()
        updated_config = SystemConfiguration(
            number_of_gsus=2,
            number_of_synchronous_generators=2,
            number_of_asynchronous_generators=0,
            number_of_transmission_owners=2,
            system_frequency_hz=59.9,
            frequency_deadband_hz=0.04,
            frequency_upper_limit_hz=60.3,
            frequency_lower_limit_hz=59.4,
            base_system_voltage_kv=13.7,
            voltage_deadband_kv=0.08,
            voltage_upper_limit_kv=14.2,
            voltage_lower_limit_kv=13.2,
            plant_power_factor=0.96,
            plant_mw_rating=75.0,
            simulation_timestep_ms=250,
        ).model_dump()

        try:
            update_status, result = self.request_json("POST", "/api/config/update", updated_config)
            self.assertEqual(update_status, 200)
            self.assertEqual(result["component_count"], 18)

            config_status, config = self.request("GET", "/api/config")
            model_status, model = self.request("GET", "/api/model")
            state_status, state = self.request("GET", "/api/state")

            self.assertEqual(config_status, 200)
            self.assertEqual(model_status, 200)
            self.assertEqual(state_status, 200)
            self.assertEqual(config, updated_config)
            self.assertEqual(model["sampling_rate_ms"], 250)
            self.assertEqual(len(model["components"]), 18)
            self.assertEqual(
                len([item for item in model["components"] if item["type"] == "synchronous_generator"]),
                2,
            )
            self.assertEqual(
                len([item for item in model["components"] if item["type"] == "async_generator"]),
                0,
            )
            self.assertLess(state["frequency"], 59.9)
            self.assertGreaterEqual(state["frequency"], updated_config["frequency_lower_limit_hz"])
            self.assertGreaterEqual(state["components"]["bus-transmission"]["voltage"], updated_config["voltage_lower_limit_kv"] - 0.05)
            self.assertLessEqual(state["components"]["bus-transmission"]["voltage"], updated_config["voltage_upper_limit_kv"])
        finally:
            restore_status, _ = self.request_json("POST", "/api/config/update", original)
            self.assertEqual(restore_status, 200)

    def test_configuration_api_rejects_invalid_counts(self):
        invalid = self.original_system_config.model_dump()
        invalid["number_of_gsus"] = 11

        status, _ = self.request_json("POST", "/api/config/update", invalid)

        self.assertEqual(status, 422)
        self.assertEqual(ConfigLoader.load_default(), self.original_system_config)

    def test_setpoint_api_updates_model_and_live_state(self):
        reload_status, _ = self.request("POST", "/api/model/reload")
        self.assertEqual(reload_status, 200)

        get_status, setpoints = self.request("GET", "/api/setpoints")
        self.assertEqual(get_status, 200)
        self.assertEqual(setpoints["system"]["frequency_target_Hz"], 60.0)
        self.assertNotIn("power_factor", setpoints["synchronous_generators"][0])
        self.assertNotIn("power_factor", setpoints["asynchronous_generators"][0])

        update_status, updated = self.request_json(
            "POST",
            "/api/setpoints/update",
            {
                "component_id": "sync-generator-1",
                "setpoints": {
                    "MW_output": 65,
                    "MVAR_output": 15,
                },
            },
        )
        self.assertEqual(update_status, 200)
        self.assertEqual(updated["setpoints"]["MW_output"], 65)

        system_status, _ = self.request_json(
            "POST",
            "/api/setpoints/update",
            {
                "component_id": "system",
                "setpoints": {
                    "frequency_target_Hz": 59.8,
                    "voltage_target_kV": 13.75,
                },
            },
        )
        self.assertEqual(system_status, 200)

        model_status, model = self.request("GET", "/api/model")
        state_status, state = self.request("GET", "/api/state")
        self.assertEqual(model_status, 200)
        self.assertEqual(state_status, 200)
        components = {component["id"]: component for component in model["components"]}
        self.assertEqual(components["sync-generator-1"]["active_power_setpoint_MW"], 65)
        self.assertEqual(state["components"]["sync-generator-1"]["setpoints"]["MW_output"], 65)
        self.assertNotEqual(state["components"]["sync-generator-1"]["real_power"], 65000)
        self.assertGreater(state["components"]["sync-generator-1"]["real_power"], 50000)
        self.assertLess(state["components"]["sync-generator-1"]["real_power"], 100300.0)
        self.assertEqual(state["setpoints"]["system"]["frequency_target_Hz"], 59.8)
        self.assertNotAlmostEqual(state["frequency"], 59.8, places=5)
        self.assertIn("net_MW", state["power_balance"])

        final_reload_status, _ = self.request("POST", "/api/model/reload")
        self.assertEqual(final_reload_status, 200)

    def test_setpoint_api_validation_errors_are_clear(self):
        reload_status, _ = self.request("POST", "/api/model/reload")
        self.assertEqual(reload_status, 200)

        missing_status, _ = self.request_json(
            "POST",
            "/api/setpoints/update",
            {"component_id": "not-real", "setpoints": {"MW_output": 10}},
        )
        rating_status, _ = self.request_json(
            "POST",
            "/api/setpoints/update",
            {
                "component_id": "sync-generator-1",
                "setpoints": {"MW_output": 220, "MVAR_output": 50},
            },
        )
        power_factor_status, _ = self.request_json(
            "POST",
            "/api/setpoints/update",
            {
                "component_id": "async-generator-1",
                "setpoints": {"power_factor": 0.95},
            },
        )
        sync_power_factor_status, _ = self.request_json(
            "POST",
            "/api/setpoints/update",
            {
                "component_id": "sync-generator-1",
                "setpoints": {"power_factor": 0.95},
            },
        )

        self.assertEqual(missing_status, 404)
        self.assertEqual(rating_status, 422)
        self.assertEqual(power_factor_status, 422)
        self.assertEqual(sync_power_factor_status, 422)

    def test_listed_api_endpoints_work(self):
        endpoints = [
            ("GET", "/api"),
            ("GET", "/health"),
            ("POST", "/api/simulate/step"),
            ("POST", "/api/model/reload"),
            ("GET", "/api/simulation/status"),
            ("POST", "/api/simulation/daily-profile"),
            ("GET", "/api/config"),
            ("GET", "/api/setpoints"),
            ("GET", "/api/faults"),
            ("GET", "/api/scenario"),
            ("GET", "/api/scenarios"),
            ("GET", "/api/operator/log"),
            ("GET", "/api/alarms"),
            ("GET", "/api/procedures"),
            ("POST", "/api/breakers/breaker-main/open"),
            ("POST", "/api/breakers/breaker-main/close"),
            ("POST", "/api/consumer_load/consumer-load-1/unexpected_draw?unexpected_draw_active=true"),
            ("POST", "/api/async_generator/async-generator-1/operational?operational=true"),
            ("POST", "/api/scenarios/consumer_load_increase/load"),
            ("POST", "/api/operator/action"),
            ("POST", "/api/faults/clear"),
        ]
        for method, path in endpoints:
            if path == "/api/operator/action":
                status, _ = self.request_json(method, path, {"action": "open_breaker", "component": "breaker-main"})
            elif path == "/api/faults/clear":
                status, _ = self.request_json(method, path, {})
            else:
                status, _ = self.request(method, path)
            self.assertEqual(status, 200, path)

    def test_fault_injection_api_is_opt_in_and_clearable(self):
        reload_status, _ = self.request("POST", "/api/model/reload")
        self.assertEqual(reload_status, 200)

        list_status, listed = self.request("GET", "/api/faults")
        self.assertEqual(list_status, 200)
        self.assertEqual(listed["faults"], [])

        inject_status, injected = self.request_json(
            "POST",
            "/api/faults/inject",
            {
                "type": "load_multiplier",
                "target_id": "consumer-load-1",
                "multiplier": 2.0,
                "description": "API test load injection",
            },
        )
        self.assertEqual(inject_status, 200)
        self.assertEqual(injected["fault"]["id"], "load_multiplier:consumer-load-1")

        active_status, active = self.request("GET", "/api/faults")
        self.assertEqual(active_status, 200)
        self.assertEqual(active["faults"][0]["id"], "load_multiplier:consumer-load-1")

        state_status, state = self.request("GET", "/api/state")
        self.assertEqual(state_status, 200)
        self.assertEqual(len(state["fault_injections"]), 1)
        self.assertGreater(state["components"]["consumer-load-1"]["actual_power"], 200)

        clear_status, cleared = self.request_json("POST", "/api/faults/clear", {})
        self.assertEqual(clear_status, 200)
        self.assertEqual(cleared["faults"], [])

        restored_status, restored = self.request("GET", "/api/state")
        self.assertEqual(restored_status, 200)
        self.assertEqual(restored["fault_injections"], [])
        self.assertLessEqual(restored["components"]["consumer-load-1"]["actual_power"], 200)

    def test_invalid_ids_return_404(self):
        endpoints = [
            ("POST", "/api/breakers/not-real/open"),
            ("POST", "/api/consumer_load/not-real/unexpected_draw?unexpected_draw_active=true"),
            ("POST", "/api/async_generator/not-real/operational?operational=true"),
            ("POST", "/api/scenarios/not-real/load"),
        ]
        for method, path in endpoints:
            if method == "PUT":
                status, _ = self.request_json(method, path, {"scenario_id": "not-real"})
            else:
                status, _ = self.request(method, path)
            self.assertEqual(status, 404, path)

    def test_operator_action_failure_returns_400_and_logs(self):
        status, _ = self.request_json("POST", "/api/operator/action", {"action": "open_breaker", "component": "missing"})
        self.assertEqual(status, 400)

        log_status, log = self.request("GET", "/api/operator/log")
        self.assertEqual(log_status, 200)
        self.assertTrue(any(entry["component"] == "missing" and not entry["success"] for entry in log["operator_log"]))


if __name__ == "__main__":
    unittest.main()
