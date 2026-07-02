from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import List, Optional, Dict, Any, Union
from enum import Enum

class ComponentType(str, Enum):
    SOURCE = "source"
    BUS = "bus"
    TRANSFORMER = "transformer"
    GSU = "gsu"
    LOAD = "load"
    BREAKER = "breaker"
    METER = "meter"
    CONSUMER_LOAD = "consumer_load"
    SYNCHRONOUS_GENERATOR = "synchronous_generator"
    ASYNC_GENERATOR = "async_generator"
    TRANSMISSION_OWNER = "transmission_owner"

class RelayType(str, Enum):
    INST_OVERCURRENT = "50"
    TIME_OVERCURRENT = "51"
    UNDERVOLTAGE = "27"
    OVERVOLTAGE = "59"
    UNDERFREQUENCY = "81U"
    OVERFREQUENCY = "81O"

class EventType(str, Enum):
    SUDDEN_LOAD_INCREASE = "sudden_load_increase"
    SUDDEN_LOAD_DECREASE = "sudden_load_decrease"
    BREAKER_FAILURE = "breaker_failure"
    SOURCE_VOLTAGE_SAG = "source_voltage_sag"
    TRANSFORMER_OUTAGE = "transformer_outage"
    TRANSFORMER_DERATING = "transformer_derating"
    GENERATOR_OFFLINE = "generator_offline"
    GENERATOR_ONLINE = "generator_online"
    GENERATOR_TRIP = "generator_trip"
    EQUIPMENT_WEAR = "equipment_wear"
    FREQUENCY_EXCURSION = "frequency_excursion"

class EquipmentState(str, Enum):
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    ALARM = "ALARM"
    TRIPPED = "TRIPPED"
    FAILED = "FAILED"
    OFFLINE = "OFFLINE"
    READY = "READY"

class AlarmSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ALARM = "ALARM"
    CRITICAL = "CRITICAL"

class OperatorActionType(str, Enum):
    OPEN_BREAKER = "open_breaker"
    CLOSE_BREAKER = "close_breaker"
    ACKNOWLEDGE_ALARM = "acknowledge_alarm"
    RESET_RELAY = "reset_relay"
    START_GENERATOR = "start_generator"
    STOP_GENERATOR = "stop_generator"
    LOAD_SCENARIO = "load_scenario"
    EMERGENCY_SHUTDOWN = "emergency_shutdown"

class VoltageLevel(str, Enum):
    KV_138 = "13.8 kV"
    KV_138_TRANSMISSION = "138 kV"
    KV_480 = "480 V"
    KV_240 = "240 V"
    KV_600 = "600 V"
    KV_12 = "12 kV"

class SystemConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    number_of_gsus: int = Field(default=1, ge=0, le=10)
    number_of_synchronous_generators: int = Field(default=1, ge=0, le=10)
    number_of_asynchronous_generators: int = Field(default=1, ge=0, le=10)
    number_of_transmission_owners: int = Field(default=1, ge=1, le=5)
    system_frequency_hz: float = Field(default=60.0, gt=0)
    frequency_deadband_hz: float = Field(default=0.017, ge=0)
    frequency_upper_limit_hz: float = Field(default=60.5, gt=0)
    frequency_lower_limit_hz: float = Field(default=59.5, gt=0)
    base_system_voltage_kv: float = Field(default=13.8, gt=0)
    voltage_deadband_kv: float = Field(default=0.1, ge=0)
    voltage_upper_limit_kv: float = Field(default=14.49, gt=0)
    voltage_lower_limit_kv: float = Field(default=13.11, gt=0)
    oltc_number_of_steps: int = Field(default=33, ge=1)
    oltc_default_position: int = Field(default=0)
    oltc_percent_per_step: float = Field(default=0.625, gt=0)
    plant_power_factor: float = Field(default=0.95, gt=0, le=1)
    plant_mw_rating: float = Field(default=50.0, ge=0)
    simulation_timestep_ms: int = Field(default=100, ge=0)

    @model_validator(mode="after")
    def validate_plant_requirement_limits(self):
        if not self.frequency_lower_limit_hz <= self.system_frequency_hz <= self.frequency_upper_limit_hz:
            raise ValueError("frequency default must be between the lower and upper limits")
        if not self.base_system_voltage_kv >= self.voltage_lower_limit_kv:
            raise ValueError("voltage default must be greater than or equal to the lower limit")
        if not self.base_system_voltage_kv <= self.voltage_upper_limit_kv:
            raise ValueError("voltage default must be less than or equal to the upper limit")
        half_steps = self.oltc_number_of_steps // 2
        if not -half_steps <= self.oltc_default_position <= half_steps:
            raise ValueError("oltc default position must be within the configured tap range")
        return self

class Component(BaseModel):
    id: str
    type: ComponentType
    name: str
    position: Dict[str, int]
    # Common attributes for all components
    voltage_rating: Optional[VoltageLevel] = None
    power_rating: Optional[float] = None  # in kW or kVA
    wear_percent: float = Field(default=0.0, ge=0.0, le=100.0)
    
class Source(Component):
    type: ComponentType = ComponentType.SOURCE
    voltage_rating: VoltageLevel = VoltageLevel.KV_138
    # Droop control parameters for voltage
    voltage_db: Optional[float] = None  # Deadband for voltage
    voltage_upper_limit: Optional[float] = None  # Upper voltage limit
    voltage_lower_limit: Optional[float] = None  # Lower voltage limit
    voltage_default: Optional[float] = None  # Default voltage
    voltage_sag_multiplier: float = Field(default=1.0, ge=0.0)
    active_power_rating_MW: Optional[float] = None
    reactive_power_capability_MVAR: Optional[float] = None
    
class Bus(Component):
    type: ComponentType = ComponentType.BUS
    voltage_rating: VoltageLevel = VoltageLevel.KV_138

class Transformer(Component):
    type: ComponentType = ComponentType.TRANSFORMER
    primary_voltage: VoltageLevel
    secondary_voltage: VoltageLevel
    primary_voltage_kV: Optional[float] = Field(default=None, gt=0)
    secondary_voltage_kV: Optional[float] = Field(default=None, gt=0)
    rated_MVA: Optional[float] = Field(default=None, gt=0)
    derating_percent: float = Field(default=0.0, ge=0.0, le=100.0)
    turns_ratio: Optional[float] = None  # If not provided, calculated from voltage ratings

class GSU(Transformer):
    type: ComponentType = ComponentType.GSU
    transformer_id: str
    primary_voltage_kV: float
    secondary_voltage_kV: float
    rated_MVA: float
    impedance_percent: float
    number_of_tap_steps: int = 33
    default_tap_position: int = 0
    percent_per_tap_step: float = 0.625
    tap_position: int = 0
    operational_state: str = "ONLINE"
    
class Load(Component):
    type: ComponentType = ComponentType.LOAD
    power_rating: float  # in kW
    power_factor: float  # between 0 and 1
    voltage_rating: VoltageLevel = VoltageLevel.KV_480

class ConsumerLoad(Component):
    type: ComponentType = ComponentType.CONSUMER_LOAD
    power_rating: float  # in kW
    power_factor: float  # between 0 and 1
    voltage_rating: VoltageLevel = VoltageLevel.KV_480
    # Configuration for unexpected power draw
    expected_power: Optional[float] = None  # Expected power rating
    unexpected_draw_multiplier: Optional[float] = 1.0  # Multiplier for unexpected draw (e.g., 1.5 for 50% increase)
    is_unexpected_draw_active: bool = False  # Flag to indicate if unexpected draw is active

class SynchronousGenerator(Component):
    type: ComponentType = ComponentType.SYNCHRONOUS_GENERATOR
    generator_id: str
    rated_MVA: float
    rated_voltage_kV: float
    active_power_setpoint_MW: float
    reactive_power_setpoint_MVAR: float
    target_power_factor: float
    governor_enabled: bool = True
    AVR_enabled: bool = True
    operational_state: str = "ONLINE"

class AsyncGenerator(Component):
    type: ComponentType = ComponentType.ASYNC_GENERATOR
    power_rating: float  # in kW
    voltage_rating: VoltageLevel = VoltageLevel.KV_480
    # Generator parameters
    speed_rpm: Optional[float] = 1800  # Standard synchronous speed for 60Hz
    poles: int = 4  # Number of poles
    excitation_voltage: Optional[float] = None  # Excitation voltage
    reactive_power_support: bool = True  # Whether it can provide reactive power support
    is_operational: bool = False  # Whether the generator is ready to turn on
    # Power factor control parameters
    target_power_factor: float = 0.95  # Target power factor (leading or lagging)
    reactive_power_capability: Optional[float] = None  # Maximum reactive power capability in kVAR
    generator_id: Optional[str] = None
    rated_MVA: Optional[float] = None
    rated_voltage_kV: Optional[float] = None
    reactive_power_capability_MVAR: Optional[float] = None
    reactive_power_setpoint_MVAR: float = 0.0
    operational_state: str = "OFFLINE"

class TransmissionOwner(Component):
    type: ComponentType = ComponentType.TRANSMISSION_OWNER
    owner_id: str
    owner_name: str
    interconnection_voltage_kV: float
    maximum_import_MW: float
    maximum_export_MW: float
    target_frequency_Hz: float
    target_voltage_pu: float
    import_setpoint_MW: float = 0.0
    export_setpoint_MW: float = 0.0
    reactive_setpoint_MVAR: float = 0.0

class Breaker(Component):
    type: ComponentType = ComponentType.BREAKER
    state: bool = True  # True = closed, False = open
    failed: bool = False
    
class Meter(Component):
    type: ComponentType = ComponentType.METER
    voltage_rating: VoltageLevel = VoltageLevel.KV_138
    # Droop control parameters for frequency
    frequency_db: Optional[float] = None  # Deadband for frequency
    frequency_upper_limit: Optional[float] = None  # Upper frequency limit
    frequency_lower_limit: Optional[float] = None  # Lower frequency limit
    frequency_default: Optional[float] = None  # Default frequency

ComponentUnion = Union[
    Source,
    Bus,
    GSU,
    Transformer,
    Load,
    Breaker,
    Meter,
    ConsumerLoad,
    SynchronousGenerator,
    AsyncGenerator,
    TransmissionOwner,
    Component,
]

class Model(BaseModel):
    components: List[ComponentUnion]
    # Sampling rate configuration
    sampling_rate_ms: Optional[int] = 16  # Minimum sampling rate in milliseconds

class Relay(BaseModel):
    id: str
    type: RelayType
    name: str
    monitored_component_id: str
    controlled_breaker_id: str
    pickup: float
    delay_seconds: float = 0.0
    enabled: bool = True

class ScheduledEvent(BaseModel):
    id: str
    type: EventType
    time_seconds: float
    target_id: str
    value: Optional[float] = None
    multiplier: Optional[float] = None
    duration_seconds: Optional[float] = None
    description: Optional[str] = None

class Scenario(BaseModel):
    id: str = "default"
    name: str = "Default Scenario"
    description: Optional[str] = None
    components: List[ComponentUnion]
    protection: List[Relay] = []
    events: List[ScheduledEvent] = []
    sampling_rate_ms: Optional[int] = 16
    
class SystemState(BaseModel):
    components: Dict[str, Any]  # Store component states
    setpoints: Dict[str, Any] = Field(default_factory=dict)
    power_balance: Dict[str, float] = Field(default_factory=dict)
    daily_profile: Dict[str, Any] = Field(default_factory=dict)
    fault_injections: List[Dict[str, Any]] = Field(default_factory=list)
    relays: Dict[str, Any] = {}
    events: List[Dict[str, Any]] = []
    scenario: Optional[str] = None
    frequency: float = 60.0  # in Hz
    timestamp: Optional[float] = None  # Unix timestamp for state
    elapsed_seconds: float = 0.0

class BreakerAction(BaseModel):
    breaker_id: str
    action: str  # "open" or "close"

class OperatorAction(BaseModel):
    action: OperatorActionType
    component: Optional[str] = None
    value: Optional[Any] = None
