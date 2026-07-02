import time

from ..models import OperatorAction, OperatorActionType


class OperatorSystem:
    """Records operator actions and provides basic action validation."""

    def __init__(self):
        self.operator_log = []

    def log_action(self, action: OperatorAction, success: bool):
        entry = {
            "timestamp": time.time(),
            "action": action.action,
            "component": action.component,
            "success": success,
        }
        self.operator_log.append(entry)
        return entry

    def get_log(self):
        return self.operator_log

    def clear(self):
        self.operator_log.clear()
