# Electrical Diagram Simulator

A basic, continuously running single-line electrical simulator.

The live site shows:

- the connected single-line diagram
- energized and de-energized equipment
- breaker open/closed state
- voltage, current, kW, kVAR, kVA, power factor, and frequency
- simple controls for breakers, the consumer load, and the generator
- a flat table of every simulated point for logging and ML collection

This is an educational steady-state simulator, not a transient power-system or SCADA simulator.

## Run

From the repository root:

```bash
pip install -r simulator/requirements.txt
python -m uvicorn simulator.backend.api:app --host 0.0.0.0 --port 8000
```

Open:

```text
http://localhost:8000/
```

The backend simulation starts automatically. The browser refreshes the displayed state once per second.

API documentation is available at:

```text
http://localhost:8000/docs
```

## Project Structure

```text
simulator/
  README.md
  example_model.json
  scenario.json
  system_config.json
  requirements.txt
  tests.py
  schemas/
    system_config.schema.json
  backend/
    api.py
    models.py
    services/
      config_loader.py
      component_factory.py
      setpoints.py
      model_loader.py
      simulator.py
      meters.py
      protection.py
      events.py
  frontend/
    index.html
```

The live site only relies on the core model, state, status, and equipment-control APIs.

## System Configuration

Phase 1 adds a strict system configuration foundation. The example configuration is:

```text
simulator/system_config.json
```

```json
{
  "number_of_gsus": 1,
  "number_of_synchronous_generators": 1,
  "number_of_asynchronous_generators": 1,
  "number_of_transmission_owners": 1,
  "system_frequency_hz": 60.0,
  "base_system_voltage_kv": 13.8,
  "simulation_timestep_ms": 100
}
```

Allowed values:

- `number_of_gsus`: 0 to 10
- `number_of_synchronous_generators`: 0 to 10
- `number_of_asynchronous_generators`: 0 to 10
- `number_of_transmission_owners`: 1 to 5
- `system_frequency_hz`: positive number, default 60.0
- `base_system_voltage_kv`: positive number, default 13.8
- `simulation_timestep_ms`: positive integer, default 100

Unknown fields are rejected to catch misspelled configuration names.

The matching JSON Schema is:

```text
simulator/schemas/system_config.schema.json
```

Backend code can load and validate the default configuration with:

```python
from simulator.backend.services.config_loader import ConfigLoader

config = ConfigLoader.load_default()
```

An explicit file can be loaded with `ConfigLoader.load(path)`.

Phase 1 established this configuration contract. Phase 2 now consumes it to generate the live model.

## Generated Components

Phase 2 uses `system_config.json` to build the live model at startup and whenever `POST /api/model/reload` is called.

The factory is:

```text
simulator/backend/services/component_factory.py
```

It generates:

- synchronous generators
- asynchronous generators
- generator step-up transformers
- transmission owners
- breakers
- buses
- meters
- the existing basic station-service loads

IDs are deterministic and unique:

```text
sync-generator-1
sync-generator-2
async-generator-1
gsu-1
transmission-owner-1
```

The numeric suffix runs from 1 through the configured count.

Generated synchronous generators expose:

```text
generator_id
rated_MVA
rated_voltage_kV
active_power_setpoint_MW
reactive_power_setpoint_MVAR
target_power_factor
governor_enabled
AVR_enabled
operational_state
```

Generated asynchronous generators expose:

```text
generator_id
rated_MVA
rated_voltage_kV
reactive_power_capability_MVAR
operational_state
target_power_factor
```

Generated GSUs expose:

```text
transformer_id
primary_voltage_kV
secondary_voltage_kV
rated_MVA
impedance_percent
tap_position
operational_state
```

Generated transmission owners expose:

```text
owner_id
owner_name
interconnection_voltage_kV
maximum_import_MW
maximum_export_MW
target_frequency_Hz
target_voltage_pu
```

`GET /api/model` returns this generated model. With the example configuration it contains one synchronous generator, one asynchronous generator, one GSU, and one transmission owner, and uses the configured 100 ms timestep.

Phase 2 generates equipment and metadata. Phase 3 adds editable setpoints. Expanded balance calculations still belong to Phase 4.

## Operation Setpoints

Phase 3 adds a small setpoint service:

```text
simulator/backend/services/setpoints.py
```

Read the complete setpoint table:

```http
GET /api/setpoints
```

Update one component or the system:

```http
POST /api/setpoints/update
Content-Type: application/json
```

Synchronous generator example:

```json
{
  "component_id": "sync-generator-1",
  "setpoints": {
    "MW_output": 60,
    "MVAR_output": 20,
    "power_factor": 0.95
  }
}
```

Asynchronous generator example:

```json
{
  "component_id": "async-generator-1",
  "setpoints": {
    "reactive_support_MVAR": -10,
    "power_factor": 0.9
  }
}
```

Transmission owner example:

```json
{
  "component_id": "transmission-owner-1",
  "setpoints": {
    "import_MW": 125,
    "export_MW": 0,
    "voltage_target_pu": 1.02,
    "frequency_target_Hz": 60.1
  }
}
```

System example:

```json
{
  "component_id": "system",
  "setpoints": {
    "frequency_target_Hz": 60,
    "voltage_target_kV": 13.8
  }
}
```

Validation rules:

- component IDs must exist and support setpoints
- synchronous-generator MW/MVAR magnitude cannot exceed rated MVA
- asynchronous reactive support cannot exceed its MVAR capability
- transmission import/export cannot exceed owner ratings
- import and export cannot both be positive
- power factor must be greater than 0 and no more than 1
- frequency and voltage targets must be positive
- unsupported fields and non-finite numbers are rejected

Successful equipment updates are visible in:

- `GET /api/setpoints`
- `GET /api/model`
- the component `setpoints` field in `GET /api/state`
- the read-only Setpoints column in the browser variable table

System targets are available under `/api/state.setpoints.system`. The frequency target is also used as the displayed system frequency.

## Steady-State Simulation Math

Phase 4 makes the simulation consume the generated equipment and operation setpoints.

The implementation remains intentionally basic:

- the system voltage target sets source voltage
- transformers apply their primary/secondary voltage ratio
- closed breakers propagate voltage
- open breakers de-energize downstream points
- synchronous-generator MW and MVAR setpoints become live output
- asynchronous generators use rated real power plus their reactive-support setpoint when online
- transmission-owner import is supply and export is demand
- loads remain positive demand
- frequency targets are displayed without dynamic frequency modeling

Component state continues to use:

- `real_power`: kW
- `reactive_power`: kVAR
- `apparent_power`: kVA
- `power_factor`: calculated ratio
- `voltage`: V
- `frequency`: Hz

Apparent power and actual power factor are calculated from:

```text
kVA = sqrt(kW^2 + kVAR^2)
PF = abs(kW) / kVA
```

The system summary is returned under:

```text
GET /api/state
power_balance
```

It contains:

```text
generation_MW
generation_MVAR
load_MW
load_MVAR
import_MW
export_MW
net_MW
net_MVAR
net_MVA
power_factor
source_balance_MW
source_balance_MVAR
```

Balance sign convention:

```text
net MW = generation + imports - exports - loads
net MVAR = generator support - load demand
```

`source_balance_MW` and `source_balance_MVAR` are the opposite of the net result. They show the simple residual the source would absorb or provide.

Meters aggregate energized equipment in their rated-voltage section. Meter kVA and PF are calculated from the aggregated kW and kVAR rather than by adding individual kVA values.

The browser variable table includes actual component values and a final System Balance row.

Phase 4 does not include transient dynamics, waveforms, harmonics, detailed governors, detailed AVR behavior, or relay timing-curve models.

## Configuration And Setpoint Panel

Phase 5 completes the simple browser interface. It contains exactly three sections:

1. Single-Line Diagram
2. Live Simulation Variables
3. Configuration / Setpoint Panel

The configuration form edits:

- number of GSUs
- number of synchronous generators
- number of asynchronous generators
- number of transmission owners
- system frequency
- base voltage
- simulation timestep

Applying configuration validates the complete object, writes `system_config.json` atomically, regenerates the component model, and refreshes the diagram and setpoint rows.

Configuration API:

```http
GET /api/config
POST /api/config/update
```

`POST /api/config/update` accepts the complete system configuration:

```json
{
  "number_of_gsus": 1,
  "number_of_synchronous_generators": 1,
  "number_of_asynchronous_generators": 1,
  "number_of_transmission_owners": 1,
  "system_frequency_hz": 60.0,
  "base_system_voltage_kv": 13.8,
  "simulation_timestep_ms": 100
}
```

The setpoint editor creates one row for:

- system targets
- each synchronous generator
- each asynchronous generator
- each transmission owner

Each row saves through `POST /api/setpoints/update`. Successful changes immediately update the live model and variable table.

The frontend remains plain HTML, CSS, and JavaScript with no framework or dashboard dependency.

## Single-Line Connections

Components are connected in ascending `position.x` order from `example_model.json`.

Lower `x` values are upstream. Higher `x` values are downstream. A breaker blocks all components after it when open.

The default generated line is:

```text
System Source
  -> Generation Bus
  -> Generation Meter
  -> Synchronous Generator 1
  -> Asynchronous Generator 1
  -> GSU 1
  -> Main Breaker
  -> Transmission Bus
  -> Transmission Meter
  -> Transmission Owner 1
  -> Station Service Transformer
  -> Load Breaker
  -> Load Bus
  -> Load Meter
  -> 100 kW Load
  -> 200 kW Consumer Load
```

Components remain ordered by `position.x`. The current simulator intentionally treats this as one educational line rather than a branch-flow network.

### Breaker Behavior

Opening `breaker-main` leaves the source, main bus, and main meter energized, then de-energizes the entire downstream 480 V side.

Opening `breaker-load` leaves the source, transformer, main breaker, and load bus energized, then de-energizes the load panel and all later points.

Closing a breaker restores downstream voltage when its upstream path is energized.

## Adding A Simulation Point

Add a component to `simulator/example_model.json`.

Example bus:

```json
{
  "id": "bus-new",
  "type": "bus",
  "name": "New Bus",
  "position": {"x": 650, "y": 100},
  "voltage_rating": "480 V"
}
```

Choose `position.x` based on the electrical order:

- place a point before a breaker to keep it upstream
- place a point after a breaker to let that breaker isolate it
- place a meter at the `x` location where it should read voltage and power
- place a load after the breaker that should control it

After editing the model, restart the server or call:

```http
POST /api/model/reload
```

## Core API

### Static Model

```http
GET /api/model
```

Returns component IDs, names, types, positions, ratings, and configuration.

### Live State

```http
GET /api/state
```

Returns the current values for every simulation point.

### Simulation Status

```http
GET /api/simulation/status
```

Returns the background-loop status, model sampling rate, timestamp, and elapsed time.

### Breakers

```http
POST /api/breakers/{breaker_id}/open
POST /api/breakers/{breaker_id}/close
```

Examples:

```bash
curl -X POST http://localhost:8000/api/breakers/breaker-main/open
curl -X POST http://localhost:8000/api/breakers/breaker-main/close
```

### Consumer Load

```http
POST /api/consumer_load/{id}/unexpected_draw?unexpected_draw_active=true&multiplier=1.5
```

Example:

```bash
curl -X POST "http://localhost:8000/api/consumer_load/consumer-load-1/unexpected_draw?unexpected_draw_active=true&multiplier=1.5"
```

### Generator

```http
POST /api/async_generator/{id}/operational?operational=true
```

Example:

```bash
curl -X POST "http://localhost:8000/api/async_generator/async-generator-1/operational?operational=true"
```

Invalid equipment IDs return a clear error response.

## Live Variables

Each item under `/api/state.components` includes the relevant fields from:

```text
id
type
name
energized
state
voltage
current
real_power
reactive_power
apparent_power
power_factor
frequency
```

Units:

- voltage: V
- current: A
- real power: kW
- reactive power: kVAR
- apparent power: kVA
- power factor: ratio from 0 to 1
- frequency: Hz
- energized: boolean
- breaker state: `true` is closed, `false` is open

## Logging And ML

Use `/api/model` once for static metadata and poll `/api/state` for live values.

Recommended flow:

1. Read `/api/model` and index components by `id`.
2. Poll `/api/state` at the desired collection interval.
3. Write one row per timestamp and component.
4. Join live rows to model metadata by component `id`.

Suggested flat schema:

```text
timestamp,component_id,type,name,energized,state,voltage,current,real_power,reactive_power,apparent_power,power_factor,frequency
```

The internal simulation defaults to a 16 ms step. A logger usually does not need to sample that quickly. Intervals from 250 ms to 1 second are easier to inspect and store.

### Minimal Python Logger

```python
import csv
import json
import time
import urllib.request

BASE_URL = "http://localhost:8000"
FIELDS = [
    "timestamp", "component_id", "type", "name", "energized", "state",
    "voltage", "current", "real_power", "reactive_power",
    "apparent_power", "power_factor", "frequency",
]


def get_state():
    with urllib.request.urlopen(f"{BASE_URL}/api/state", timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))


with open("simulator_points.csv", "a", newline="") as output:
    writer = csv.DictWriter(output, fieldnames=FIELDS)
    if output.tell() == 0:
        writer.writeheader()

    while True:
        state = get_state()
        for component_id, point in state["components"].items():
            writer.writerow({
                "timestamp": state["timestamp"],
                "component_id": component_id,
                "type": point.get("type"),
                "name": point.get("name"),
                "energized": point.get("energized"),
                "state": point.get("state"),
                "voltage": point.get("voltage"),
                "current": point.get("current"),
                "real_power": point.get("real_power"),
                "reactive_power": point.get("reactive_power"),
                "apparent_power": point.get("apparent_power"),
                "power_factor": point.get("power_factor"),
                "frequency": point.get("frequency"),
            })
        output.flush()
        time.sleep(1)
```

Use component `id` as the stable dataset key. Keep raw observations before feature engineering.

## Tests

Run:

```bash
python simulator/tests.py
```

The tests cover system configuration validation and persistence, configuration-driven model regeneration, generated component counts and IDs, required equipment fields, setpoint updates and validation, voltage propagation, generator MW/MVAR/MVA/PF math, transmission import/export, system MW/MVAR balance, rated-section meter aggregation, generated `/api/model` data, live state, the three-section frontend, breaker controls, and invalid IDs.
