class ProcedureSystem:
    """Static operator procedures for training."""

    def __init__(self):
        self.procedures = [
            {
                "id": "recover-main-breaker",
                "name": "Recover from main breaker trip",
                "steps": [
                    "Verify source voltage",
                    "Inspect relay trip",
                    "Reset relay",
                    "Close breaker",
                    "Verify load restoration",
                ],
            },
            {
                "id": "respond-source-voltage-sag",
                "name": "Respond to source voltage sag",
                "steps": [
                    "Verify main meter voltage",
                    "Acknowledge undervoltage alarm",
                    "Check affected load voltage",
                    "Wait for source recovery or isolate affected feeder",
                ],
            },
            {
                "id": "bring-generator-online",
                "name": "Bring generator online",
                "steps": [
                    "Verify generator ready state",
                    "Start generator",
                    "Verify voltage and frequency",
                    "Verify reactive support",
                ],
            },
            {
                "id": "recover-transformer-outage",
                "name": "Recover from transformer outage",
                "steps": [
                    "Confirm transformer offline alarm",
                    "Open downstream breaker",
                    "Inspect transformer status",
                    "Restore transformer or keep feeder isolated",
                ],
            },
            {
                "id": "respond-underfrequency",
                "name": "Respond to underfrequency event",
                "steps": [
                    "Verify frequency at main meter",
                    "Acknowledge underfrequency alarm",
                    "Reduce load if required",
                    "Verify frequency recovery",
                ],
            },
        ]

    def list_procedures(self):
        return self.procedures
