import time

from ..models import AlarmSeverity


class AlarmSystem:
    """Maintains active alarms until acknowledged or condition clears."""

    def __init__(self):
        self.alarms = {}

    def evaluate(self, simulator):
        active_ids = set()
        state = simulator.get_system_state()

        for component_id, point in state.components.items():
            voltage = point.get("voltage", 0.0)
            frequency = point.get("frequency", state.frequency)
            equipment_state = point.get("equipment_state")

            if point.get("energized") and voltage and voltage < 0.9 * self._nominal_voltage(point):
                active_ids.add(self._raise("undervoltage", component_id, "Undervoltage detected", AlarmSeverity.ALARM))
            if point.get("energized") and voltage and voltage > 1.1 * self._nominal_voltage(point):
                active_ids.add(self._raise("overvoltage", component_id, "Overvoltage detected", AlarmSeverity.ALARM))
            if point.get("energized") and frequency < 59.0:
                active_ids.add(self._raise("underfrequency", component_id, "Underfrequency detected", AlarmSeverity.ALARM))
            if point.get("energized") and frequency > 61.0:
                active_ids.add(self._raise("overfrequency", component_id, "Overfrequency detected", AlarmSeverity.ALARM))
            if equipment_state == "FAILED":
                active_ids.add(self._raise("failed", component_id, "Equipment failed", AlarmSeverity.CRITICAL))
            if point.get("type") == "breaker" and point.get("failed"):
                active_ids.add(self._raise("breaker-failed-operation", component_id, "Breaker operation failed", AlarmSeverity.CRITICAL))
            if equipment_state == "TRIPPED":
                active_ids.add(self._raise("tripped", component_id, "Equipment tripped", AlarmSeverity.CRITICAL))
            if equipment_state == "OFFLINE" and point.get("type") in ("transformer", "async_generator"):
                active_ids.add(self._raise("offline", component_id, f"{point.get('name')} offline", AlarmSeverity.WARNING))
            if point.get("type") in ("load", "consumer_load") and point.get("actual_power", point.get("real_power", 0.0)) > point.get("base_power", point.get("real_power", 0.0)):
                active_ids.add(self._raise("load-exceeded", component_id, "Load exceeded rating", AlarmSeverity.WARNING))
            if point.get("overloaded"):
                active_ids.add(self._raise("overload", component_id, "Equipment overloaded", AlarmSeverity.ALARM))
            wear_percent = point.get("wear_percent", 0.0)
            if wear_percent >= 95.0:
                active_ids.add(self._raise("equipment-wear-critical", component_id, "Critical equipment wear", AlarmSeverity.CRITICAL))
            elif wear_percent >= 80.0:
                active_ids.add(self._raise("equipment-wear", component_id, "Equipment wear warning", AlarmSeverity.WARNING))

        for alarm_id in list(self.alarms):
            if alarm_id not in active_ids:
                del self.alarms[alarm_id]

    def _nominal_voltage(self, point):
        voltage = point.get("voltage", 0.0)
        if voltage >= 1:
            return voltage
        if voltage > 0:
            return 0.48
        return 1.0

    def _raise(self, kind, component_id, message, severity):
        alarm_id = f"{kind}:{component_id}"
        alarm = self.alarms.get(alarm_id)
        if alarm is None:
            alarm = {
                "id": alarm_id,
                "timestamp": time.time(),
                "severity": severity,
                "message": message,
                "component": component_id,
                "active": True,
                "acknowledged": False,
            }
            self.alarms[alarm_id] = alarm
        else:
            alarm["active"] = True
        return alarm_id

    def acknowledge(self, alarm_id):
        alarm = self.alarms.get(alarm_id)
        if alarm is None:
            return False
        alarm["acknowledged"] = True
        return True

    def clear_acknowledged(self):
        for alarm_id in list(self.alarms):
            if self.alarms[alarm_id].get("acknowledged"):
                del self.alarms[alarm_id]

    def clear_all(self):
        self.alarms.clear()

    def list_alarms(self):
        return list(self.alarms.values())
