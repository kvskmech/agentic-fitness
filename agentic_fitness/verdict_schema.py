VERDICT_SCHEMA = {
    "type": "object",
    "required": ["overall_status", "overall_score", "confidence", "checks"],
    "properties": {
        "overall_status": {
            "type": "string",
            "enum": ["pass", "advisory", "fail", "escalate"],
        },
        "overall_score": {
            "type": "number",
            "minimum": 0,
            "maximum": 1,
        },
        "confidence": {
            "type": "number",
            "minimum": 0,
            "maximum": 1,
        },
        "checks": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "id",
                    "name",
                    "status",
                    "score",
                    "confidence",
                    "evidence",
                    "rationale",
                    "recommendation",
                ],
                "properties": {
                    "id": {"type": "string"},
                    "name": {"type": "string"},
                    "status": {
                        "type": "string",
                        "enum": ["pass", "advisory", "fail", "escalate"],
                    },
                    "score": {"type": "number"},
                    "confidence": {"type": "number"},
                    "evidence": {"type": "array", "items": {"type": "string"}},
                    "rationale": {"type": "string"},
                    "recommendation": {"type": "string"},
                },
            },
        },
        "human_escalation_reason": {"type": "string"},
    },
}
