import time


class ScoringSystem:
    """Small deterministic operator training score."""

    def __init__(self):
        self.started_at = time.time()
        self.correct_actions = 0
        self.incorrect_actions = 0
        self.alarms_acknowledged = 0

    def reset(self):
        self.started_at = time.time()
        self.correct_actions = 0
        self.incorrect_actions = 0
        self.alarms_acknowledged = 0

    def record_action(self, success: bool):
        if success:
            self.correct_actions += 1
        else:
            self.incorrect_actions += 1

    def record_alarm_ack(self, success: bool):
        self.record_action(success)
        if success:
            self.alarms_acknowledged += 1

    def summary(self):
        score = 100 - (self.incorrect_actions * 8)
        score += min(self.correct_actions, 10)
        score = max(0, min(100, score))
        return {
            "score": score,
            "correct_actions": self.correct_actions,
            "incorrect_actions": self.incorrect_actions,
            "time_to_recover": round(time.time() - self.started_at, 1),
            "alarms_acknowledged": self.alarms_acknowledged,
        }
