import asyncio
from contextlib import suppress
from fastapi import FastAPI, HTTPException
from fastapi import Body
from fastapi.responses import FileResponse
from pathlib import Path
from pydantic import ValidationError

from .models import Model, OperatorAction, OperatorActionType, Scenario, SystemConfiguration, SystemState
from .services.model_loader import ModelLoader
from .services.simulator import Simulator
from .services.alarms import AlarmSystem
from .services.operator import OperatorSystem
from .services.procedures import ProcedureSystem
from .services.config_loader import ConfigLoader
from .services.fault_injection import FaultInjectionError, FaultInjectionSystem
from .services.setpoints import SetpointError, SetpointNotFoundError, SetpointService

# Initialize the FastAPI app
app = FastAPI(title="Electrical Diagram Simulator API", version="1.0.0")

# Global variables to store model and simulator
model: Model = None
scenario: Scenario = None
simulator: Simulator = None
setpoint_service: SetpointService = None
alarm_system = AlarmSystem()
operator_system = OperatorSystem()
procedure_system = ProcedureSystem()
fault_injection_system = FaultInjectionSystem()
simulation_task: asyncio.Task = None
state_lock = asyncio.Lock()
FRONTEND_INDEX = Path(__file__).resolve().parents[1] / "frontend" / "index.html"

async def simulation_loop():
    """Continuously advance the simulator at the configured sampling interval."""
    while True:
        if simulator is not None:
            sampling_rate_ms = simulator.model.sampling_rate_ms
            interval = 1.0 if sampling_rate_ms == 0 else max((sampling_rate_ms or 16) / 1000, 0.001)
            async with state_lock:
                simulator.simulate_step()
                alarm_system.evaluate(simulator)
            await asyncio.sleep(interval)
        else:
            await asyncio.sleep(0.1)

@app.get("/")
async def root():
    """Serve the simulator frontend."""
    if not FRONTEND_INDEX.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    return FileResponse(FRONTEND_INDEX)

@app.get("/api")
async def api_info():
    """Return basic API information."""
    return {
        "name": "Electrical Diagram Simulator API",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
        "endpoints": [
            "/api/model",
            "/api/state",
            "/api/simulate/step",
            "/api/model/reload",
            "/api/simulation/status",
            "/api/config",
            "/api/config/update",
            "/api/faults",
            "/api/faults/inject",
            "/api/faults/clear",
            "/api/setpoints",
            "/api/setpoints/update",
            "/api/alarms",
            "/api/breakers/{breaker_id}/open",
            "/api/breakers/{breaker_id}/close",
            "/api/consumer_load/{consumer_load_id}/unexpected_draw",
            "/api/async_generator/{generator_id}/operational"
        ]
    }

def build_simulator(loaded_scenario: Scenario) -> tuple:
    loaded_model = Model(components=loaded_scenario.components, sampling_rate_ms=loaded_scenario.sampling_rate_ms)
    loaded_setpoints = SetpointService(loaded_model, ConfigLoader.load_default())
    loaded_simulator = Simulator(
        loaded_model,
        protection=loaded_scenario.protection,
        events=loaded_scenario.events,
        scenario_id=loaded_scenario.id,
        setpoint_service=loaded_setpoints,
    )
    return loaded_model, loaded_simulator, loaded_setpoints

@app.on_event("startup")
async def load_model():
    """Generate and load the configured model at startup."""
    global model, scenario, simulator, setpoint_service, simulation_task
    try:
        scenario = ModelLoader.load_generated_scenario()
        model, simulator, setpoint_service = build_simulator(scenario)
        fault_injection_system.clear(simulator)
        async with state_lock:
            simulator.simulate_step()
            alarm_system.evaluate(simulator)
        simulation_task = asyncio.create_task(simulation_loop())
    except Exception as e:
        print(f"Error loading model: {e}")
        raise HTTPException(status_code=500, detail="Failed to load model")

@app.on_event("shutdown")
async def stop_simulation():
    """Stop the background simulation loop."""
    global simulation_task
    if simulation_task is not None:
        simulation_task.cancel()
        with suppress(asyncio.CancelledError):
            await simulation_task
        simulation_task = None

@app.get("/api/model", response_model=Model)
async def get_model():
    """Get the current system model"""
    if model is None:
        raise HTTPException(status_code=500, detail="Model not loaded")
    return model

@app.get("/api/scenario", response_model=Scenario)
async def get_scenario():
    """Get the loaded scenario configuration."""
    if scenario is None:
        raise HTTPException(status_code=500, detail="Scenario not loaded")
    return scenario

@app.get("/api/scenarios")
async def list_scenarios():
    """List reusable scenario overlays."""
    scenarios_dir = Path(__file__).resolve().parents[1] / "scenarios"
    items = []
    if scenarios_dir.exists():
        for path in sorted(scenarios_dir.glob("*.json")):
            items.append({"id": path.stem, "path": str(path.name)})
    return {"scenarios": items}

@app.get("/api/state", response_model=SystemState)
async def get_system_state():
    """Get the current system state"""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")
    async with state_lock:
        return simulator.get_system_state()

@app.get("/api/config", response_model=SystemConfiguration)
async def get_configuration():
    try:
        return ConfigLoader.load_default()
    except (OSError, ValueError) as error:
        raise HTTPException(status_code=500, detail=f"Failed to load configuration: {error}")

@app.post("/api/config/update")
async def update_configuration(payload: dict = Body(...)):
    global model, scenario, simulator, setpoint_service
    try:
        new_config = SystemConfiguration.model_validate(payload)
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=error.errors())

    try:
        new_model = ModelLoader.load_generated_model_from_config(new_config)
        new_scenario = ModelLoader.generated_scenario_from_model(new_model)
        new_setpoint_service = SetpointService(new_model, new_config)
        new_simulator = Simulator(
            new_model,
            protection=[],
            events=[],
            scenario_id=new_scenario.id,
            setpoint_service=new_setpoint_service,
        )
        new_simulator.simulate_step()

        async with state_lock:
            ConfigLoader.save(new_config)
            scenario = new_scenario
            model = new_model
            simulator = new_simulator
            setpoint_service = new_setpoint_service
            alarm_system.clear_acknowledged()
            alarm_system.evaluate(simulator)
        return {
            "status": "success",
            "config": new_config,
            "component_count": len(new_model.components),
        }
    except OSError as error:
        raise HTTPException(status_code=500, detail=f"Failed to save configuration: {error}")

@app.get("/api/setpoints")
async def get_setpoints():
    if setpoint_service is None:
        raise HTTPException(status_code=500, detail="Setpoint service not initialized")
    async with state_lock:
        return setpoint_service.get_all()

@app.post("/api/setpoints/update")
async def update_setpoints(payload: dict = Body(...)):
    if setpoint_service is None or simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")

    component_id = payload.get("component_id")
    values = payload.get("setpoints")
    if not component_id:
        raise HTTPException(status_code=422, detail="component_id is required")

    try:
        async with state_lock:
            result = setpoint_service.update(component_id, values)
            simulator.simulate_step()
            alarm_system.evaluate(simulator)
        return {"status": "success", **result}
    except SetpointNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except SetpointError as error:
        raise HTTPException(status_code=422, detail=str(error))

@app.post("/api/breakers/{breaker_id}/open")
async def open_breaker(breaker_id: str):
    """Open a breaker"""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")
    
    async with state_lock:
        success = simulator.update_breaker_state(breaker_id, False)
        if success:
            simulator.simulate_step()
            alarm_system.evaluate(simulator)
    if not success:
        raise HTTPException(status_code=404, detail="Breaker not found")

    return {"status": "success", "breaker_id": breaker_id, "state": "open"}

@app.post("/api/breakers/{breaker_id}/close")
async def close_breaker(breaker_id: str):
    """Close a breaker"""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")
    
    async with state_lock:
        success = simulator.update_breaker_state(breaker_id, True)
        if success:
            simulator.simulate_step()
            alarm_system.evaluate(simulator)
    if not success:
        raise HTTPException(status_code=404, detail="Breaker not found")

    return {"status": "success", "breaker_id": breaker_id, "state": "closed"}

@app.post("/api/simulate/step")
async def simulate_step():
    """Perform one simulation step"""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")
    
    async with state_lock:
        state = simulator.simulate_step()
        alarm_system.evaluate(simulator)
    return {"status": "success", "state": state}

@app.get("/api/faults")
async def list_fault_injections():
    """List active opt-in fault injections."""
    return {"faults": fault_injection_system.list()}

@app.post("/api/faults/inject")
async def inject_fault(payload: dict = Body(...)):
    """Inject a runtime-only fault. No faults are active unless this endpoint is used."""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")
    fault_type = payload.get("type")
    target_id = payload.get("target_id")
    if not fault_type or not target_id:
        raise HTTPException(status_code=422, detail="type and target_id are required")
    try:
        async with state_lock:
            injection = fault_injection_system.inject(
                simulator,
                fault_type=fault_type,
                target_id=target_id,
                value=payload.get("value"),
                multiplier=payload.get("multiplier"),
                description=payload.get("description"),
            )
            simulator.simulate_step()
            alarm_system.evaluate(simulator)
        return {"status": "success", "fault": injection, "faults": fault_injection_system.list()}
    except FaultInjectionError as error:
        raise HTTPException(status_code=422, detail=str(error))

@app.post("/api/faults/clear")
async def clear_fault_injections(payload: dict = Body(default={})):
    """Clear one or all runtime-only fault injections and restore touched equipment."""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")
    try:
        async with state_lock:
            cleared = fault_injection_system.clear(simulator, payload.get("fault_id"))
            simulator.simulate_step()
            alarm_system.clear_acknowledged()
            alarm_system.evaluate(simulator)
        return {"status": "success", "cleared": cleared, "faults": fault_injection_system.list()}
    except FaultInjectionError as error:
        raise HTTPException(status_code=404, detail=str(error))

@app.post("/api/model/reload")
async def reload_model():
    """Regenerate the live model from system_config.json."""
    global model, scenario, simulator, setpoint_service
    try:
        new_scenario = ModelLoader.load_generated_scenario()
        new_model, new_simulator, new_setpoint_service = build_simulator(new_scenario)
        async with state_lock:
            scenario = new_scenario
            model = new_model
            simulator = new_simulator
            setpoint_service = new_setpoint_service
            fault_injection_system.clear(simulator)
            simulator.simulate_step()
            alarm_system.clear_acknowledged()
            alarm_system.evaluate(simulator)
        return {"status": "success", "message": "Model reloaded"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reload model: {str(e)}")

@app.post("/api/scenarios/{scenario_id}/load")
async def load_named_scenario(scenario_id: str):
    """Load a reusable training scenario overlay."""
    global model, scenario, simulator, setpoint_service
    try:
        new_scenario = ModelLoader.load_named_scenario(scenario_id)
        new_model, new_simulator, new_setpoint_service = build_simulator(new_scenario)
        async with state_lock:
            scenario = new_scenario
            model = new_model
            simulator = new_simulator
            setpoint_service = new_setpoint_service
            fault_injection_system.clear(simulator)
            simulator.simulate_step()
            alarm_system.clear_acknowledged()
            alarm_system.evaluate(simulator)
        return {"status": "success", "scenario_id": new_scenario.id, "name": new_scenario.name}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Scenario not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load scenario: {str(e)}")

@app.post("/api/consumer_load/{consumer_load_id}/unexpected_draw")
async def set_unexpected_draw(consumer_load_id: str, unexpected_draw_active: bool, multiplier: float = 1.5):
    """Set unexpected draw for a consumer load"""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")
    
    async with state_lock:
        success = simulator.update_consumer_load_draw(consumer_load_id, unexpected_draw_active, multiplier)
        if success:
            simulator.simulate_step()
            alarm_system.evaluate(simulator)
    if not success:
        raise HTTPException(status_code=404, detail="Consumer load not found")

    return {"status": "success", "consumer_load_id": consumer_load_id, "unexpected_draw_active": unexpected_draw_active, "multiplier": multiplier}

@app.post("/api/async_generator/{generator_id}/operational")
async def set_generator_operational(generator_id: str, operational: bool):
    """Set operational state for an asynchronous generator"""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")
    
    async with state_lock:
        success = simulator.update_async_generator_state(generator_id, operational)
        if success:
            simulator.simulate_step()
            alarm_system.evaluate(simulator)
    if not success:
        raise HTTPException(status_code=404, detail="Generator not found")

    return {"status": "success", "generator_id": generator_id, "operational": operational}

@app.get("/api/simulation/status")
async def simulation_status():
    """Get background simulation status."""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")
    return {
        "running": simulation_task is not None and not simulation_task.done(),
        "sampling_rate_ms": simulator.model.sampling_rate_ms,
        "timestamp": simulator.get_system_state().timestamp,
        "elapsed_seconds": simulator.get_system_state().elapsed_seconds,
        "scenario": simulator.get_system_state().scenario,
        "daily_profile": simulator.get_system_state().daily_profile,
    }

@app.post("/api/simulation/daily-profile")
async def configure_daily_profile(payload: dict = Body(default={})):
    """Run a sinusoidal 24-hour usage profile in real time or accelerated time."""
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")

    mode = payload.get("mode", "off")
    if mode == "real_time":
        enabled = True
        duration_seconds = 86400.0
    elif mode == "accelerated":
        enabled = True
        duration_seconds = float(payload.get("duration_seconds", 120.0))
    elif mode == "off":
        enabled = False
        duration_seconds = simulator.daily_profile_duration_seconds
    else:
        raise HTTPException(status_code=422, detail="mode must be off, real_time, or accelerated")

    async with state_lock:
        profile = simulator.configure_daily_profile(enabled, duration_seconds)
        simulator.simulate_step()
        alarm_system.evaluate(simulator)
    return {"status": "success", "mode": mode, "daily_profile": profile}

@app.get("/api/operator/log")
async def get_operator_log():
    return {"operator_log": operator_system.get_log()}

@app.post("/api/operator/action")
async def operator_action(action: OperatorAction):
    global model, scenario, simulator, setpoint_service
    if simulator is None:
        raise HTTPException(status_code=500, detail="Simulator not initialized")

    success = False
    async with state_lock:
        if action.action == OperatorActionType.OPEN_BREAKER:
            success = bool(action.component) and simulator.update_breaker_state(action.component, False)
        elif action.action == OperatorActionType.CLOSE_BREAKER:
            success = bool(action.component) and simulator.update_breaker_state(action.component, True)
        elif action.action == OperatorActionType.ACKNOWLEDGE_ALARM:
            success = bool(action.component) and alarm_system.acknowledge(action.component)
        elif action.action == OperatorActionType.RESET_RELAY:
            success = bool(action.component) and simulator.protection_system.reset_relay(action.component, simulator)
        elif action.action == OperatorActionType.START_GENERATOR:
            success = bool(action.component) and simulator.update_async_generator_state(action.component, True)
        elif action.action == OperatorActionType.STOP_GENERATOR:
            success = bool(action.component) and simulator.update_async_generator_state(action.component, False)
        elif action.action == OperatorActionType.LOAD_SCENARIO:
            try:
                new_scenario = ModelLoader.load_named_scenario(str(action.component or action.value))
                new_model, new_simulator, new_setpoint_service = build_simulator(new_scenario)
                scenario = new_scenario
                model = new_model
                simulator = new_simulator
                setpoint_service = new_setpoint_service
                success = True
            except FileNotFoundError:
                success = False
        elif action.action == OperatorActionType.EMERGENCY_SHUTDOWN:
            for component in simulator.model.components:
                if getattr(getattr(component, "type", None), "value", None) == "breaker":
                    component.state = False
            success = True

        entry = operator_system.log_action(action, success)
        simulator.simulate_step()
        alarm_system.evaluate(simulator)

    if not success:
        raise HTTPException(status_code=400, detail={"message": "Operator action failed", "log": entry})
    return {"status": "success", "log": entry}

@app.get("/api/alarms")
async def get_alarms():
    if simulator is not None:
        async with state_lock:
            alarm_system.evaluate(simulator)
    return {"alarms": alarm_system.list_alarms()}

@app.post("/api/alarms/{alarm_id}/acknowledge")
async def acknowledge_alarm(alarm_id: str):
    success = alarm_system.acknowledge(alarm_id)
    operator_system.log_action(
        OperatorAction(action=OperatorActionType.ACKNOWLEDGE_ALARM, component=alarm_id),
        success,
    )
    if not success:
        raise HTTPException(status_code=404, detail="Alarm not found")
    return {"status": "success", "alarm_id": alarm_id}

@app.post("/api/alarms/clear")
async def clear_alarms():
    alarm_system.clear_acknowledged()
    return {"status": "success", "alarms": alarm_system.list_alarms()}

@app.get("/api/procedures")
async def get_procedures():
    return {"procedures": procedure_system.list_procedures()}

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
