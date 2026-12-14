"""Compatibility adapter for FR-177's logical field names (#550).

All rule checks live in checked_rule; this boundary only translates inputs
and errors for existing callers.
"""


def validate_configuration(values):
    """Return checked_rule errors in the original logical-name representation."""
    from company1.rules.config import (
        _ORDER_MESSAGES,
        MAN_DOWN_NUMBERS,
        RuleErrors,
        checked_rule,
        load_defaults,
    )

    configuration = {key: values[name] for key, name in MAN_DOWN_NUMBERS.items()}
    try:
        checked_rule(
            "man_down", {"enabled": True, **configuration}, load_defaults("man_down")
        )
    except RuleErrors as error:
        return [
            {
                "field": MAN_DOWN_NUMBERS[entry["field"]],
                "code": "threshold_order"
                if entry["message"] == _ORDER_MESSAGES.get(entry["field"])
                else "positive_finite",
                "message": entry["message"],
            }
            for entry in error.errors
        ]
    return []
