import copy
import json
import time
from pathlib import Path


class InstructorService:
    """File-backed scenario authoring service for instructors."""

    DIFFICULTIES = {"BEGINNER", "INTERMEDIATE", "ADVANCED"}
    REQUIRED_FIELDS = {
        "scenario_id",
        "name",
        "description",
        "difficulty",
        "estimated_duration_minutes",
        "learning_objectives",
        "initial_system_state",
        "events",
        "expected_operator_actions",
        "scoring_rules",
        "pass_fail_criteria",
        "instructor_notes",
    }

    def __init__(self, data_dir=None):
        self.data_dir = data_dir or Path(__file__).resolve().parents[2] / "data" / "instructor_scenarios"
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def list_scenarios(self):
        scenarios = []
        for path in sorted(self.data_dir.glob("*.json")):
            data = self._read_path(path)
            scenarios.append({
                "scenario_id": data.get("scenario_id", path.stem),
                "name": data.get("name", path.stem),
                "difficulty": data.get("difficulty"),
                "estimated_duration_minutes": data.get("estimated_duration_minutes"),
            })
        return scenarios

    def create(self, data):
        scenario_id = data.get("scenario_id")
        if not scenario_id:
            raise ValueError("scenario_id is required")
        path = self._path(scenario_id)
        if path.exists():
            raise FileExistsError(scenario_id)
        data = self._normalize(data)
        self._write_path(path, data)
        return data

    def get(self, scenario_id):
        path = self._path(scenario_id)
        if not path.exists():
            raise FileNotFoundError(scenario_id)
        return self._read_path(path)

    def update(self, scenario_id, data):
        path = self._path(scenario_id)
        if not path.exists():
            raise FileNotFoundError(scenario_id)
        data = self._normalize({**data, "scenario_id": scenario_id})
        self._write_path(path, data)
        return data

    def delete(self, scenario_id):
        path = self._path(scenario_id)
        if not path.exists():
            raise FileNotFoundError(scenario_id)
        path.unlink()
        return True

    def duplicate(self, scenario_id, new_scenario_id=None):
        original = self.get(scenario_id)
        duplicate = copy.deepcopy(original)
        duplicate["scenario_id"] = new_scenario_id or f"{scenario_id}-copy"
        duplicate["name"] = f"{original.get('name', scenario_id)} Copy"
        duplicate["created_at"] = time.time()
        return self.create(duplicate)

    def validate(self, scenario_id_or_data):
        data = self.get(scenario_id_or_data) if isinstance(scenario_id_or_data, str) else scenario_id_or_data
        errors = []
        warnings = []

        missing = sorted(field for field in self.REQUIRED_FIELDS if field not in data)
        errors.extend(f"Required field missing: {field}" for field in missing)

        if data.get("difficulty") not in self.DIFFICULTIES:
            errors.append(f"Invalid difficulty value: {data.get('difficulty')}")

        initial = data.get("initial_system_state", {}) or {}
        components = data.get("components") or initial.get("components", [])
        protection = data.get("protection") or initial.get("protection", [])
        component_ids = [component.get("id") for component in components]
        component_id_set = set(component_ids)
        breaker_ids = {component.get("id") for component in components if component.get("type") == "breaker"}

        duplicates = sorted({component_id for component_id in component_ids if component_ids.count(component_id) > 1})
        errors.extend(f"Duplicate component id: {component_id}" for component_id in duplicates)

        for relay in protection:
            monitored = relay.get("monitored_component_id")
            breaker = relay.get("controlled_breaker_id")
            if monitored and monitored not in component_id_set:
                errors.append(f"Relay {relay.get('id')} references missing component {monitored}")
            if breaker and breaker not in breaker_ids:
                errors.append(f"Relay {relay.get('id')} references missing breaker {breaker}")

        last_time = -1
        for event in data.get("events", []):
            event_time = event.get("time_seconds")
            target_id = event.get("target_id")
            if target_id and target_id not in component_id_set:
                errors.append(f"Event {event.get('id')} references missing component {target_id}")
            if event_time is None:
                errors.append(f"Event {event.get('id')} is missing time_seconds")
            elif event_time < last_time:
                errors.append("Invalid timeline ordering: events must be sorted by time_seconds")
            else:
                last_time = event_time

        for action in data.get("expected_operator_actions", []):
            component = action.get("component")
            if component and component not in component_id_set and not component.startswith("relay-"):
                errors.append(f"Expected operator action {action.get('action')} references missing component {component}")

        expected_actions = {action.get("action") for action in data.get("expected_operator_actions", [])}
        for rule in data.get("scoring_rules", []):
            action = rule.get("action")
            if action and action not in expected_actions:
                errors.append(f"Scoring rule references missing expected action {action}")

        if not data.get("pass_fail_criteria"):
            errors.append("Pass/fail criteria missing")
        if not data.get("instructor_notes"):
            warnings.append("Scenario has no instructor notes")
        if not data.get("learning_objectives"):
            warnings.append("Scenario has no learning objectives")

        return {"valid": not errors, "errors": errors, "warnings": warnings}

    def preview(self, scenario_id):
        data = self.get(scenario_id)
        initial = data.get("initial_system_state", {}) or {}
        components = data.get("components") or initial.get("components", [])
        protection = data.get("protection") or initial.get("protection", [])
        return {
            "scenario_id": data.get("scenario_id"),
            "name": data.get("name"),
            "difficulty": data.get("difficulty"),
            "estimated_duration_minutes": data.get("estimated_duration_minutes"),
            "initial_state_summary": {
                "components": len(components),
                "breakers": len([item for item in components if item.get("type") == "breaker"]),
                "loads": len([item for item in components if item.get("type") in ("load", "consumer_load")]),
                "relays": len(protection),
            },
            "event_timeline": data.get("events", []),
            "expected_operator_actions": data.get("expected_operator_actions", []),
            "relay_protection_behavior": protection,
            "scoring_rules": data.get("scoring_rules", []),
            "pass_fail_criteria": data.get("pass_fail_criteria", {}),
        }

    def export(self, scenario_id):
        return self.get(scenario_id)

    def import_scenario(self, data):
        scenario_id = data.get("scenario_id")
        if not scenario_id:
            raise ValueError("scenario_id is required")
        if self._path(scenario_id).exists():
            return self.update(scenario_id, data)
        return self.create(data)

    def to_runtime_scenario(self, scenario_id):
        data = self.get(scenario_id)
        initial = data.get("initial_system_state", {}) or {}
        return {
            "id": data.get("scenario_id"),
            "name": data.get("name"),
            "description": data.get("description"),
            "sampling_rate_ms": data.get("sampling_rate_ms", 16),
            "components": data.get("components") or initial.get("components", []),
            "protection": data.get("protection") or initial.get("protection", []),
            "events": data.get("events", []),
        }

    def _normalize(self, data):
        normalized = copy.deepcopy(data)
        normalized.setdefault("created_at", time.time())
        normalized["updated_at"] = time.time()
        normalized.setdefault("difficulty", "BEGINNER")
        normalized.setdefault("estimated_duration_minutes", 10)
        normalized.setdefault("learning_objectives", [])
        normalized.setdefault("initial_system_state", {"components": [], "protection": []})
        normalized.setdefault("events", [])
        normalized.setdefault("expected_operator_actions", [])
        normalized.setdefault("scoring_rules", [])
        normalized.setdefault("pass_fail_criteria", {})
        normalized.setdefault("instructor_notes", "")
        return normalized

    def _path(self, scenario_id):
        return self.data_dir / f"{scenario_id}.json"

    def _read_path(self, path):
        with open(path, "r") as f:
            return json.load(f)

    def _write_path(self, path, data):
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
