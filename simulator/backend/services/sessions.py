import json
import time
import uuid
from pathlib import Path
from typing import Optional


class SessionSystem:
    """Training session manager with simple JSON persistence."""

    SAVE_STATUSES = {"COMPLETED", "ABORTED", "FAILED"}

    def __init__(self, data_dir: Optional[Path] = None, snapshot_interval_seconds: float = 1.0):
        self.data_dir = data_dir or Path(__file__).resolve().parents[2] / "data" / "sessions"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.snapshot_interval_seconds = snapshot_interval_seconds
        self.sessions = {}
        self.active_session_id = None
        self._last_snapshot_at = 0.0

    def start(self, scenario_id: str, operator_name: str = "Operator"):
        session_id = f"session-{uuid.uuid4().hex[:12]}"
        session = {
            "session_id": session_id,
            "scenario_id": scenario_id,
            "started_at": time.time(),
            "ended_at": None,
            "status": "RUNNING",
            "operator_name": operator_name,
            "active_scenario": scenario_id,
            "operator_actions": [],
            "alarms": [],
            "score": {},
            "timeline": [],
            "final_result": None,
            "instructor_notes": "",
        }
        self.sessions[session_id] = session
        self.active_session_id = session_id
        self._last_snapshot_at = 0.0
        return session

    def list_sessions(self):
        sessions = list(self.sessions.values())
        for path in self.data_dir.glob("*.json"):
            if not any(item["session_id"] == path.stem for item in sessions):
                try:
                    sessions.append(self.load(path.stem))
                except FileNotFoundError:
                    pass
        return [
            {
                "session_id": item["session_id"],
                "scenario_id": item["scenario_id"],
                "operator_name": item["operator_name"],
                "started_at": item["started_at"],
                "ended_at": item["ended_at"],
                "status": item["status"],
            }
            for item in sessions
        ]

    def get(self, session_id: str):
        if session_id in self.sessions:
            return self.sessions[session_id]
        return self.load(session_id)

    def pause(self, session_id: str):
        session = self.get(session_id)
        session["status"] = "PAUSED"
        return session

    def resume(self, session_id: str):
        session = self.get(session_id)
        session["status"] = "RUNNING"
        self.active_session_id = session_id
        return session

    def complete(self, session_id: str, final_result: str = "completed"):
        return self._finish(session_id, "COMPLETED", final_result)

    def abort(self, session_id: str, final_result: str = "aborted"):
        return self._finish(session_id, "ABORTED", final_result)

    def _finish(self, session_id: str, status: str, final_result: str):
        session = self.get(session_id)
        session["status"] = status
        session["ended_at"] = time.time()
        session["final_result"] = final_result
        if self.active_session_id == session_id:
            self.active_session_id = None
        self.save(session)
        return session

    def record_if_due(self, simulator, alarm_system, operator_system, scoring_system, force: bool = False):
        if self.active_session_id is None:
            return None
        session = self.sessions.get(self.active_session_id)
        if session is None or session["status"] != "RUNNING":
            return None

        now = time.time()
        if not force and now - self._last_snapshot_at < self.snapshot_interval_seconds:
            return None
        self._last_snapshot_at = now

        snapshot = self.build_snapshot(simulator, alarm_system, scoring_system)
        session["timeline"].append(snapshot)
        session["operator_actions"] = list(operator_system.get_log())
        session["alarms"] = alarm_system.list_alarms()
        session["score"] = scoring_system.summary()
        return snapshot

    def build_snapshot(self, simulator, alarm_system, scoring_system):
        state = simulator.get_system_state()
        component_states = state.components
        return {
            "timestamp": time.time(),
            "simulation_time": state.elapsed_seconds,
            "components": component_states,
            "breaker_states": {
                component_id: {
                    "state": point.get("state"),
                    "energized": point.get("energized"),
                    "equipment_state": point.get("equipment_state"),
                }
                for component_id, point in component_states.items()
                if point.get("type") == "breaker"
            },
            "relay_states": state.relays,
            "active_alarms": alarm_system.list_alarms(),
            "meter_values": {
                component_id: {
                    "voltage": point.get("voltage"),
                    "current": point.get("current"),
                    "real_power": point.get("real_power"),
                    "reactive_power": point.get("reactive_power"),
                    "apparent_power": point.get("apparent_power"),
                    "power_factor": point.get("power_factor"),
                    "frequency": point.get("frequency"),
                    "energized": point.get("energized"),
                }
                for component_id, point in component_states.items()
                if point.get("type") == "meter"
            },
            "frequency": state.frequency,
            "score": scoring_system.summary(),
        }

    def save(self, session):
        path = self.data_dir / f"{session['session_id']}.json"
        with open(path, "w") as f:
            json.dump(session, f, indent=2, default=str)
        return path

    def load(self, session_id: str):
        path = self.data_dir / f"{session_id}.json"
        if not path.exists():
            raise FileNotFoundError(session_id)
        with open(path, "r") as f:
            session = json.load(f)
        self.sessions[session_id] = session
        return session

    def timeline(self, session_id: str):
        return self.get(session_id).get("timeline", [])

    def report(self, session_id: str):
        session = self.get(session_id)
        score = session.get("score", {})
        actions = session.get("operator_actions", [])
        alarms = session.get("alarms", [])
        relay_trips = []
        breaker_operations = []
        failed_operations = []

        for action in actions:
            if action.get("action") in ("open_breaker", "close_breaker", "emergency_shutdown"):
                breaker_operations.append(action)
            if not action.get("success"):
                failed_operations.append(action)

        for snapshot in session.get("timeline", []):
            for relay_id, relay in snapshot.get("relay_states", {}).items():
                if relay.get("tripped") and relay_id not in relay_trips:
                    relay_trips.append(relay_id)

        return {
            "session_id": session["session_id"],
            "operator_name": session["operator_name"],
            "scenario_id": session["scenario_id"],
            "final_score": score.get("score", 0),
            "correct_actions": score.get("correct_actions", 0),
            "incorrect_actions": score.get("incorrect_actions", 0),
            "alarms_acknowledged": score.get("alarms_acknowledged", 0),
            "unacknowledged_alarms": [alarm for alarm in alarms if not alarm.get("acknowledged")],
            "time_to_recover": score.get("time_to_recover", 0),
            "relay_trips": relay_trips,
            "breaker_operations": breaker_operations,
            "failed_operations": failed_operations,
            "instructor_notes": session.get("instructor_notes", ""),
        }


class ReplaySystem:
    """Read-only replay of persisted session timelines."""

    def __init__(self, session_system: SessionSystem):
        self.session_system = session_system
        self.loaded_session = None
        self.frame_index = 0

    def load(self, session_id: str):
        self.loaded_session = self.session_system.get(session_id)
        self.frame_index = 0
        return self.current()

    def exit(self):
        self.loaded_session = None
        self.frame_index = 0

    def current(self):
        if self.loaded_session is None:
            return {"loaded": False, "frame_index": None, "frame": None}
        timeline = self.loaded_session.get("timeline", [])
        frame = timeline[self.frame_index] if timeline else None
        return {
            "loaded": True,
            "session_id": self.loaded_session["session_id"],
            "frame_index": self.frame_index,
            "frame_count": len(timeline),
            "frame": frame,
        }

    def next(self):
        if self.loaded_session is None:
            return self.current()
        max_index = max(len(self.loaded_session.get("timeline", [])) - 1, 0)
        self.frame_index = min(self.frame_index + 1, max_index)
        return self.current()

    def previous(self):
        if self.loaded_session is None:
            return self.current()
        self.frame_index = max(self.frame_index - 1, 0)
        return self.current()

    def jump(self, timestamp: float):
        if self.loaded_session is None:
            return self.current()
        timeline = self.loaded_session.get("timeline", [])
        if not timeline:
            return self.current()
        self.frame_index = min(
            range(len(timeline)),
            key=lambda index: abs(timeline[index].get("timestamp", 0.0) - timestamp),
        )
        return self.current()
