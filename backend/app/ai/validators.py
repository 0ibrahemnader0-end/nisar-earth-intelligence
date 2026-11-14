import json
import re
from typing import Any

FORBIDDEN_WORDS = [
    "safe",
    "dangerous",
    "hazardous",
    "risk-free",
    "safety",
    "hazard",
    "آمن",
    "خطير",
    "خطرة",
    "مخاطر",
    "خالي من المخاطر",
    "سليم",
]

REQUIRED_KEYS = ["what_happened", "possible_explanation", "recommended_actions"]


def extract_numbers_from_text(text: str) -> list[float]:
    """Extract all numeric values (integers and floats) from text."""
    matches = re.findall(r"[-+]?\b\d+(?:\.\d+)?\b", text)
    numbers: list[float] = []
    for m in matches:
        try:
            numbers.append(float(m))
        except ValueError:
            continue
    return numbers


def extract_numbers_from_data(data: Any) -> set[float]:
    """Recursively extract all numeric values from dicts, lists, strings, and numbers."""
    numbers: set[float] = set()

    if isinstance(data, (int, float)):
        numbers.add(float(data))
    elif isinstance(data, str):
        for num in extract_numbers_from_text(data):
            numbers.add(num)
    elif isinstance(data, dict):
        for k, v in data.items():
            if isinstance(k, str):
                for num in extract_numbers_from_text(k):
                    numbers.add(num)
            numbers.update(extract_numbers_from_data(v))
    elif isinstance(data, (list, tuple, set)):
        for item in data:
            numbers.update(extract_numbers_from_data(item))
    elif hasattr(data, "__dict__"):
        numbers.update(extract_numbers_from_data(vars(data)))

    return numbers


def validate_response(
    response_text: str, input_data: dict[str, Any]
) -> tuple[bool, dict[str, Any] | None, str | None]:
    """
    Validate Gemini AI response text against scientific integrity rules:
    1. Must be strictly valid JSON with required keys: what_happened, possible_explanation, recommended_actions.
    2. Must NOT contain forbidden risk/safety words.
    3. Must NOT invent or hallucinate numbers not present in the input data (±1% tolerance).
    
    Returns: (is_valid, parsed_dict, error_message)
    """
    if not response_text or not response_text.strip():
        return False, None, "Response is empty."

    # Strip markdown fence if present
    cleaned = response_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)
        cleaned = cleaned.strip()

    # 1. Parse JSON
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as e:
        return False, None, f"Invalid JSON structure: {str(e)}"

    if not isinstance(parsed, dict):
        return False, None, "Response JSON root must be an object/dict."

    # 2. Check required keys
    for req_key in REQUIRED_KEYS:
        if req_key not in parsed:
            return False, None, f"Missing required key: '{req_key}'."

    if not isinstance(parsed["recommended_actions"], list):
        return False, None, "'recommended_actions' must be a list of strings."

    # 3. Check forbidden words
    full_text = (
        f"{parsed.get('what_happened', '')} "
        f"{parsed.get('possible_explanation', '')} "
        f"{' '.join(str(a) for a in parsed.get('recommended_actions', []))}"
    ).lower()

    for word in FORBIDDEN_WORDS:
        # Check boundary for latin words, direct substring for arabic
        if re.search(r"[a-zA-Z]", word):
            if re.search(r"\b" + re.escape(word) + r"\b", full_text):
                return False, None, f"Response contains forbidden word: '{word}'."
        else:
            if word in full_text:
                return False, None, f"Response contains forbidden word: '{word}'."

    # 4. Check for hallucinated numbers
    input_numbers = extract_numbers_from_data(input_data)
    response_numbers = extract_numbers_from_text(full_text)

    for r_num in response_numbers:
        matched = False
        for in_num in input_numbers:
            # Check within 1% relative tolerance or 0.05 absolute difference
            tolerance = max(0.05, abs(in_num) * 0.01)
            if abs(r_num - in_num) <= tolerance:
                matched = True
                break
        if not matched:
            return (
                False,
                None,
                f"Response contains unauthorized number '{r_num}' not present in input data.",
            )

    return True, parsed, None
