"""Minimal JSON-schema-style validator (stdlib only)."""
from __future__ import annotations

from typing import Any


def validate(instance: Any, schema: dict, path: str = "$") -> list:
    errors = []
    if not isinstance(schema, dict):
        return ["schema_not_object"]
    typ = schema.get("type")
    mapping = {"object": dict, "array": list, "string": str, "integer": int,
               "boolean": bool, "number": (int, float), "null": type(None)}
    types = typ if isinstance(typ, list) else [typ]
    if typ and not any(t in mapping and isinstance(instance, mapping[t]) for t in types):
        return [path + ": wrong_type"]
    if "integer" in types and isinstance(instance, bool):
        return [path + ": bool_not_integer"]
    if "const" in schema and instance != schema["const"]:
        errors.append(path + ": const_mismatch")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(path + ": enum_mismatch")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(path + "." + key + ": required")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in instance:
                if key not in props:
                    errors.append(path + "." + key + ": additional")
        for key, subschema in props.items():
            if key in instance:
                errors.extend(validate(instance[key], subschema, path + "." + key))
    if isinstance(instance, list) and "items" in schema:
        for i, item in enumerate(instance):
            errors.extend(validate(item, schema["items"], path + "[" + str(i) + "]"))
    return errors
