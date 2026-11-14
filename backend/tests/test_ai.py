import json
import pytest

from app.ai.validators import validate_response


def test_valid_response_passes():
    """Verify that a compliant response with valid keys and matching input numbers passes."""
    input_data = {
        "affected_area_km2": 14.5,
        "max_change_db": 3.8,
        "status": "Changes Detected",
    }
    response_text = json.dumps({
        "what_happened": "Measurements indicate that 14.5 km² was affected with a maximum change of 3.8 dB.",
        "possible_explanation": "New construction activity is a possible explanation for the observed radar backscatter increase.",
        "recommended_actions": [
            "Perform optical satellite verification.",
            "Consult municipal infrastructure permits.",
        ],
    })

    is_valid, parsed, error = validate_response(response_text, input_data)
    assert is_valid is True
    assert error is None
    assert parsed is not None
    assert len(parsed["recommended_actions"]) == 2


def test_invalid_json_fails():
    """Verify that non-JSON or malformed outputs are promptly rejected."""
    bad_output = "Here is the summary:\nWhat happened: Inundation detected.\nPossible explanation: Heavy rain."
    is_valid, parsed, error = validate_response(bad_output, {})
    assert is_valid is False
    assert parsed is None
    assert "JSON" in error


def test_invented_numbers_rejected():
    """Verify that any hallucinated or ungrounded numerical values trigger rejection."""
    input_data = {"affected_area_km2": 12.0}
    # Response introduces hallucinated "450"
    hallucinated_response = json.dumps({
        "what_happened": "Satellite data detected 450 km² of widespread alteration.",
        "possible_explanation": "Possible sediment deposition.",
        "recommended_actions": ["Inspect perimeter."],
    })

    is_valid, parsed, error = validate_response(hallucinated_response, input_data)
    assert is_valid is False
    assert parsed is None
    assert "unauthorized number" in error


@pytest.mark.parametrize("forbidden_term", [
    "safe",
    "dangerous",
    "hazardous",
    "risk-free",
    "آمن",
    "خطير",
])
def test_forbidden_words_rejected(forbidden_term: str):
    """Verify that value-laden, risk, and safety terminology is strictly forbidden."""
    input_data = {"value": 5.0}
    response_text = json.dumps({
        "what_happened": f"Measurements show 5.0 units, indicating conditions are {forbidden_term}.",
        "possible_explanation": "Possible atmospheric fluctuation.",
        "recommended_actions": ["Verify locally."],
    })

    is_valid, parsed, error = validate_response(response_text, input_data)
    assert is_valid is False
    assert parsed is None
    assert "forbidden word" in error


def test_missing_keys_rejected():
    """Verify that JSON missing any of the three mandatory schema keys is rejected."""
    input_data = {"area": 10.0}
    incomplete_response = json.dumps({
        "what_happened": "Area changed by 10.0 km².",
        # 'possible_explanation' and 'recommended_actions' omitted
    })

    is_valid, parsed, error = validate_response(incomplete_response, input_data)
    assert is_valid is False
    assert parsed is None
    assert "Missing required key" in error
