def analyze_system(data: dict, history: list | None = None) -> dict:
    voltage = data.get("voltage", 0)
    current = data.get("current", 0)
    frequency = data.get("frequency", 0)
    active_power = data.get("active_power", 0)
    reactive_power = data.get("reactive_power", 0)
    equipment_health = data.get("equipment_health", 0)

    history = history or []
    recent = history[-20:] if len(history) >= 20 else history

    def trend(metric: str, current_value: float) -> dict:
        values = [
            item.get(metric, 0)
            for item in recent
            if item.get(metric) is not None
        ]

        if not values:
            return {
                "direction": "stable",
                "change_pct": 0,
                "average": 0,
                "min": 0,
                "max": 0,
                "volatility": 0,
            }

        avg = sum(values) / len(values)
        minimum = min(values)
        maximum = max(values)

        change_pct = 0 if avg == 0 else ((current_value - avg) / avg) * 100
        volatility = maximum - minimum

        if change_pct > 5:
            direction = "rising"
        elif change_pct < -5:
            direction = "falling"
        else:
            direction = "stable"

        return {
            "direction": direction,
            "change_pct": round(change_pct, 2),
            "average": round(avg, 2),
            "min": round(minimum, 2),
            "max": round(maximum, 2),
            "volatility": round(volatility, 2),
        }

    trend_summary = {
        "voltage_trend": trend("voltage", voltage),
        "current_trend": trend("current", current),
        "frequency_trend": trend("frequency", frequency),
        "power_trend": trend("active_power", active_power),
        "reactive_power_trend": trend("reactive_power", reactive_power),
    }

    predictive_summary = {
        "overload_probability": 0,
        "maintenance_priority": "Low",
        "estimated_time_to_risk": "Not projected",
        "confidence": 83,
        "timeline": [
            {
            "day": "Today",
            "status": "Normal Operation",
        },
        {
            "day": "3 Days",
            "status": "Inspect feeder loading",
        },
        {
            "day": "7 Days",
            "status": "Monitor current trend",
        },
        {
            "day": "10 Days",
            "status": "Maintenance recommended",
        },
    ],
}
    
#
    if current > 700 and trend_summary["current_trend"]["direction"] == "rising":
        predictive_summary["overload_probability"] = 75
        predictive_summary["maintenance_priority"] = "Medium"
        predictive_summary["estimated_time_to_risk"] = "15-30 minutes"

    elif current > 700:
        predictive_summary["overload_probability"] = 55
        predictive_summary["maintenance_priority"] = "Medium"
        predictive_summary["estimated_time_to_risk"] = "Monitor continuously"

    elif reactive_power > 150:
        predictive_summary["overload_probability"] = 35
        predictive_summary["maintenance_priority"] = "Low"
        predictive_summary["estimated_time_to_risk"] = "No immediate overload risk"

    risk_score = 0
    insights = []

    if voltage < 470 or voltage > 490:
        risk_score += 25
        insights.append({
            "title": "Voltage Deviation",
            "description": f"Voltage is {voltage} V, outside the nominal operating band.",
            "severity": "Medium",
            "confidence": 90,
            "recommendation": "Inspect voltage regulation and transformer output.",
        })

    if current > 700:
        risk_score += 20
        insights.append({
            "title": "High Load Condition",
            "description": (
                f"Current draw is elevated at {current} A. "
                f"Recent average is {trend_summary['current_trend']['average']} A "
                f"and trend is {trend_summary['current_trend']['direction']}."
            ),
            "severity": "Medium",
            "confidence": 88,
            "recommendation": "Monitor feeder capacity and consider load balancing.",
        })

    if frequency < 59.8 or frequency > 60.2:
        risk_score += 30
        insights.append({
            "title": "Frequency Instability",
            "description": f"Frequency is {frequency} Hz, which may indicate grid instability.",
            "severity": "High",
            "confidence": 92,
            "recommendation": "Check generator/grid synchronization.",
        })

    if reactive_power > 150:
        risk_score += 15
        insights.append({
            "title": "Reactive Power Elevated",
            "description": (
                f"Reactive power is {reactive_power} kVAR. "
                f"Recent average is {trend_summary['reactive_power_trend']['average']} kVAR "
                f"and trend is {trend_summary['reactive_power_trend']['direction']}."
            ),
            "severity": "Low",
            "confidence": 84,
            "recommendation": "Evaluate power factor correction opportunities.",
        })

    if equipment_health < 90:
        risk_score += 30
        insights.append({
            "title": "Equipment Health Warning",
            "description": f"Equipment health is {equipment_health}%.",
            "severity": "High",
            "confidence": 91,
            "recommendation": "Schedule preventive maintenance inspection.",
        })

    if active_power > 350:
        risk_score += 15
        insights.append({
            "title": "High Power Demand",
            "description": (
                f"Active power demand is {active_power} kW. "
                f"Recent average is {trend_summary['power_trend']['average']} kW "
                f"and trend is {trend_summary['power_trend']['direction']}."
            ),
            "severity": "Medium",
            "confidence": 86,
            "recommendation": "Review load distribution and peak demand patterns.",
        })

    if trend_summary["current_trend"]["direction"] == "rising":
        risk_score += 10
        insights.append({
            "title": "Current Trend Increasing",
            "description": (
                f"Current is {trend_summary['current_trend']['change_pct']}% "
                "above its recent average."
            ),
            "severity": "Medium",
            "confidence": 82,
            "recommendation": "Continue monitoring load growth and feeder capacity.",
        })

    if trend_summary["reactive_power_trend"]["direction"] == "rising":
        risk_score += 10
        insights.append({
            "title": "Reactive Power Trend Increasing",
            "description": (
                f"Reactive power is {trend_summary['reactive_power_trend']['change_pct']}% "
                "above its recent average."
            ),
            "severity": "Low",
            "confidence": 80,
            "recommendation": "Monitor power factor and consider capacitor bank support if the trend continues.",
        })

    if predictive_summary["overload_probability"] >= 50:
        insights.append({
            "title": "Predictive Load Risk",
            "description": (
                f"Estimated overload probability is "
                f"{predictive_summary['overload_probability']}%. "
                f"Estimated time to risk: "
                f"{predictive_summary['estimated_time_to_risk']}."
            ),
            "severity": predictive_summary["maintenance_priority"],
            "confidence": 83,
            "recommendation": "Review feeder loading and prepare mitigation if current remains elevated.",
        })

    risk_score = min(risk_score, 100)

    if risk_score >= 70:
        overall_risk = "High"
    elif risk_score >= 35:
        overall_risk = "Medium"
    else:
        overall_risk = "Low"

    if not insights:
        insights.append({
            "title": "System Operating Normally",
            "description": (
                "Voltage, current, frequency, and equipment health are within "
                "expected operating ranges."
            ),
            "severity": "Low",
            "confidence": 96,
            "recommendation": "Continue normal monitoring.",
        })

    return {
        "overall_risk": overall_risk,
        "risk_score": risk_score,
        "summary": (
            f"Overall system risk is {overall_risk}. "
            f"Voltage is {voltage} V, frequency is {frequency} Hz, "
            f"current is {current} A, and equipment health is {equipment_health}%. "
            f"Estimated overload probability is "
            f"{predictive_summary['overload_probability']}%. "
            f"Continue monitoring system conditions."
        ),
        "trends": trend_summary,
        "prediction": predictive_summary,
        "insights": insights,
    }