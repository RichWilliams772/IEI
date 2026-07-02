import json
from pathlib import Path
from typing import Dict, Any
from .component_factory import ComponentFactory
from .config_loader import ConfigLoader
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
    Relay,
    Scenario,
    ScheduledEvent,
    Source,
    SynchronousGenerator,
    Transformer,
    TransmissionOwner,
)

class ModelLoader:
    COMPONENT_TYPES = {
        'source': Source,
        'bus': Bus,
        'transformer': Transformer,
        'gsu': GSU,
        'load': Load,
        'breaker': Breaker,
        'meter': Meter,
        'consumer_load': ConsumerLoad,
        'synchronous_generator': SynchronousGenerator,
        'async_generator': AsyncGenerator,
        'transmission_owner': TransmissionOwner,
    }

    @staticmethod
    def load_model_from_json(file_path: str) -> Model:
        """Load a model from a JSON file"""
        scenario = ModelLoader.load_scenario_from_json(file_path)
        return Model(components=scenario.components, sampling_rate_ms=scenario.sampling_rate_ms)

    @staticmethod
    def load_scenario_from_json(file_path: str) -> Scenario:
        """Load a full training scenario from JSON."""
        with open(file_path, 'r') as f:
            data = json.load(f)

        components = ModelLoader._load_components(data.get('components', []))
        protection = [Relay(**relay_data) for relay_data in data.get('protection', [])]
        events = [ScheduledEvent(**event_data) for event_data in data.get('events', [])]

        return Scenario(
            id=data.get("id", "default"),
            name=data.get("name", "Default Scenario"),
            description=data.get("description"),
            components=components,
            protection=protection,
            events=events,
            sampling_rate_ms=data.get("sampling_rate_ms", 16),
        )

    @staticmethod
    def _load_components(component_data):
        components = []
        for comp_data in component_data:
            comp_type = comp_data.get('type')
            component_cls = ModelLoader.COMPONENT_TYPES.get(comp_type, Component)
            components.append(component_cls(**comp_data))
        return components
    
    @staticmethod
    def load_example_model() -> Model:
        """Load an example model for testing"""
        scenario = ModelLoader.load_default_scenario()
        return Model(components=scenario.components, sampling_rate_ms=scenario.sampling_rate_ms)

    @staticmethod
    def load_generated_model() -> Model:
        """Generate the live model from system_config.json."""
        return ModelLoader.load_generated_model_from_config(ConfigLoader.load_default())

    @staticmethod
    def load_generated_model_from_config(config) -> Model:
        """Generate a live model from an already validated configuration."""
        return ComponentFactory.build_model(config)

    @staticmethod
    def generated_scenario_from_model(generated_model: Model) -> Scenario:
        """Wrap a generated model for the existing simulator lifecycle."""
        return Scenario(
            id="generated-system",
            name="Configuration Generated System",
            description="Single-line model generated from system_config.json",
            components=generated_model.components,
            protection=[],
            events=[],
            sampling_rate_ms=generated_model.sampling_rate_ms,
        )

    @staticmethod
    def load_generated_scenario() -> Scenario:
        """Wrap the generated model for the existing simulator lifecycle."""
        return ModelLoader.generated_scenario_from_model(ModelLoader.load_generated_model())

    @staticmethod
    def load_default_scenario() -> Scenario:
        """Load the default training scenario."""
        scenario_path = Path(__file__).resolve().parents[2] / "scenario.json"
        return ModelLoader.load_scenario_from_json(str(scenario_path))

    @staticmethod
    def load_named_scenario(scenario_id: str) -> Scenario:
        """Load a reusable scenario overlay by id."""
        base = ModelLoader.load_default_scenario()
        scenarios_dir = Path(__file__).resolve().parents[2] / "scenarios"
        scenario_path = scenarios_dir / f"{scenario_id}.json"
        if not scenario_path.exists():
            raise FileNotFoundError(f"Scenario not found: {scenario_id}")

        with open(scenario_path, "r") as f:
            overlay = json.load(f)

        components = base.components
        protection = base.protection
        events = [ScheduledEvent(**event_data) for event_data in overlay.get("events", [])]
        if overlay.get("components"):
            components = ModelLoader._load_components(overlay["components"])
        if overlay.get("protection"):
            protection = [Relay(**relay_data) for relay_data in overlay["protection"]]

        return Scenario(
            id=overlay.get("id", base.id),
            name=overlay.get("name", base.name),
            description=overlay.get("description", base.description),
            components=components,
            protection=protection,
            events=events,
            sampling_rate_ms=overlay.get("sampling_rate_ms", base.sampling_rate_ms),
        )
