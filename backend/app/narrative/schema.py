"""JSON schema for the model's answer (validated with jsonschema)."""
from jsonschema import Draft7Validator

NARRATIVE_SCHEMA = {
    "type": "object", "required": ["claims"], "additionalProperties": False,
    "properties": {"claims": {"type": "array", "minItems": 1, "maxItems": 12, "items": {
        "type": "object", "required": ["text", "evidenceIds"], "additionalProperties": False,
        "properties": {
            "text": {"type": "string", "minLength": 10, "maxLength": 400},
            "evidenceIds": {"type": "array", "minItems": 1, "maxItems": 6, "uniqueItems": True, "items": {"type": "string", "pattern": "^[a-z0-9_]+\\.[a-z0-9_]+$"}}}}}},
}
_validator = Draft7Validator(NARRATIVE_SCHEMA)


def shape_errors(obj) -> list[str]:
    """[] when the object matches the schema, else short '<path> <message>' strings."""
    return [f"/{'/'.join(str(p) for p in e.absolute_path)} {e.message}".replace("// ", "/ ") for e in sorted(_validator.iter_errors(obj), key=lambda e: list(e.absolute_path))]
