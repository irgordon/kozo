from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict

from harness.codes import OK, SCHEMA_INVALID
from harness.validator import BaseValidator, ValidationResult

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCHEMA_DIR = _REPO_ROOT / "schemas"
_SCHEMA_PATHS = {
    "bounded_isolated_syscall_service": _SCHEMA_DIR / "bounded_isolated_syscall_service_contract.v0.schema.json",
    "bounded_isolated_syscall": _SCHEMA_DIR / "bounded_isolated_syscall_contract.v0.schema.json",
    "bounded_syscall_contract": _SCHEMA_DIR / "bounded_syscall_contract.v0.schema.json",
    "bounded_isolated_cr3_switch_contract": _SCHEMA_DIR / "bounded_isolated_cr3_switch_contract.v0.schema.json",
    "bounded_context_switch_contract_v0": _SCHEMA_DIR / "bounded_context_switch_contract.v0.schema.json",
    "bounded_timer_delivery_contract_v1": _SCHEMA_DIR / "bounded_timer_delivery_contract.v1.schema.json",
    "bounded_timer_delivery_contract": _SCHEMA_DIR / "bounded_timer_delivery_contract.schema.json",
    "fixed_user_request_boundary_contract_v2": _SCHEMA_DIR / "fixed_user_request_boundary_contract.v2.schema.json",
    "fixed_user_execution_context_contract_v1": _SCHEMA_DIR / "fixed_user_execution_context_contract.v1.schema.json",
    "bounded_repeated_user_session_contract_v1": _SCHEMA_DIR / "bounded_repeated_user_session_contract.v1.schema.json",
    "bounded_page_fault_contract": _SCHEMA_DIR / "bounded_page_fault_contract.schema.json",
    "bounded_user_exception_recovery_contract": _SCHEMA_DIR / "bounded_user_exception_recovery_contract.schema.json",
    "fixed_rust_user_execution_contract": _SCHEMA_DIR / "fixed_rust_user_execution_contract.schema.json",
    "fixed_user_request_boundary_contract_v1": _SCHEMA_DIR / "fixed_user_request_boundary_contract.v1.schema.json",
    "todo": _SCHEMA_DIR / "todo.schema.json",
    "runtime": _SCHEMA_DIR / "runtime.schema.json",
    "latest_verify": _SCHEMA_DIR / "latest_verify.schema.json",
    "agent_context": _SCHEMA_DIR / "agent_context.schema.json",
    "kozo_abi_manifest": _SCHEMA_DIR / "kozo_abi_manifest.schema.json",
    "syscall_boundary_contract": _SCHEMA_DIR / "syscall_boundary_contract.schema.json",
    "syscall_table_contract": _SCHEMA_DIR / "syscall_table_contract.schema.json",
    "syscall_class_contract": _SCHEMA_DIR / "syscall_class_contract.schema.json",
    "syscall_catalog": _SCHEMA_DIR / "syscall_catalog.schema.json",
    "runtime_evidence_taxonomy": _SCHEMA_DIR / "runtime_evidence_taxonomy.schema.json",
    "runtime_halt_contract": _SCHEMA_DIR / "runtime_halt_contract.schema.json",
    "runtime_progression_contract": _SCHEMA_DIR / "runtime_progression_contract.schema.json",
    "runtime_progression_entry_contract": _SCHEMA_DIR / "runtime_progression_entry_contract.schema.json",
    "runtime_progression_stages": _SCHEMA_DIR / "runtime_progression_stages.schema.json",
    "stack_initialization_evidence_contract": _SCHEMA_DIR / "stack_initialization_evidence_contract.schema.json",
    "memory_initialization_evidence_contract": _SCHEMA_DIR / "memory_initialization_evidence_contract.schema.json",
    "controlled_runtime_loop_contract": _SCHEMA_DIR / "controlled_runtime_loop_contract.schema.json",
    "first_governed_runtime_capability": _SCHEMA_DIR / "first_governed_runtime_capability.schema.json",
    "cpu_extended_state_initialization_contract": _SCHEMA_DIR / "cpu_extended_state_initialization_contract.schema.json",
    "runtime_state_transition_capability": _SCHEMA_DIR / "runtime_state_transition_capability.schema.json",
    "fixed_user_mapping_foundation": _SCHEMA_DIR / "fixed_user_mapping_foundation.schema.json",
    "bounded_privilege_transition_probe_contract": _SCHEMA_DIR / "bounded_privilege_transition_probe_contract.schema.json",
    "fixed_user_request_boundary_contract": _SCHEMA_DIR / "fixed_user_request_boundary_contract.schema.json",
    "bounded_user_response_consumption_contract": _SCHEMA_DIR / "bounded_user_response_consumption_contract.schema.json",
    "fixed_user_runtime_status_service_contract": _SCHEMA_DIR / "fixed_user_runtime_status_service_contract.schema.json",
    "fixed_user_execution_context_contract": _SCHEMA_DIR / "fixed_user_execution_context_contract.schema.json",
    "bounded_repeated_user_session_contract": _SCHEMA_DIR / "bounded_repeated_user_session_contract.schema.json",
}


def _load_schema(name: str) -> Dict[str, Any]:
    try:
        return json.loads(_SCHEMA_PATHS[name].read_text())
    except KeyError as exc:
        raise ValueError(f"Unknown schema document {name!r}") from exc


def _validate_type(value: Any, expected: str, path: str) -> None:
    checks = {
        "array": lambda item: isinstance(item, list),
        "boolean": lambda item: isinstance(item, bool),
        "integer": lambda item: isinstance(item, int) and not isinstance(item, bool),
        "object": lambda item: isinstance(item, dict),
        "string": lambda item: isinstance(item, str),
    }
    if expected not in checks:
        raise ValueError(f"{path}: unsupported schema type {expected!r}")
    if not checks[expected](value):
        raise ValueError(f"{path}: expected {expected}, got {type(value).__name__}")


def _validate_object(value: Dict[str, Any], schema: Dict[str, Any], path: str) -> None:
    properties = schema.get("properties", {})
    required = schema.get("required", [])
    for key in required:
        if key not in value:
            raise ValueError(f"{path}: missing required property {key!r}")
    if schema.get("additionalProperties") is False:
        extras = sorted(set(value.keys()) - set(properties.keys()))
        if extras:
            raise ValueError(f"{path}: unexpected properties {extras}")
    for key, subschema in properties.items():
        if key in value:
            _validate_schema(value[key], subschema, f"{path}.{key}")


def _validate_array(value: list[Any], schema: Dict[str, Any], path: str) -> None:
    min_items = schema.get("minItems")
    if isinstance(min_items, int) and len(value) < min_items:
        raise ValueError(f"{path}: expected at least {min_items} items")
    item_schema = schema.get("items")
    if isinstance(item_schema, dict):
        for index, item in enumerate(value):
            _validate_schema(item, item_schema, f"{path}[{index}]")


def _validate_string(value: str, schema: Dict[str, Any], path: str) -> None:
    pattern = schema.get("pattern")
    if isinstance(pattern, str) and re.search(pattern, value) is None:
        raise ValueError(f"{path}: value does not match pattern {pattern!r}")


def _validate_enum_and_const(value: Any, schema: Dict[str, Any], path: str) -> None:
    if "const" in schema and value != schema["const"]:
        raise ValueError(f"{path}: expected constant value {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"{path}: expected one of {schema['enum']!r}")


def _validate_schema(value: Any, schema: Dict[str, Any], path: str) -> None:
    expected_type = schema.get("type")
    if isinstance(expected_type, str):
        _validate_type(value, expected_type, path)
    _validate_enum_and_const(value, schema, path)
    if expected_type == "object":
        _validate_object(value, schema, path)
    if expected_type == "array":
        _validate_array(value, schema, path)
    if expected_type == "string":
        _validate_string(value, schema, path)


def validate_named_document(name: str, data: Dict[str, Any]) -> None:
    _validate_schema(data, _load_schema(name), name)


class SchemaValidator(BaseValidator):
    name = "schema"
    subsystem = "schema"

    def validate(self, artifact_bundle):
        try:
            validate_named_document("todo", artifact_bundle["todo"])
            validate_named_document("runtime", artifact_bundle["runtime"])
        except (KeyError, ValueError) as exc:
            return ValidationResult.fail(
                code=SCHEMA_INVALID,
                detail=f"Schema validation failed: {exc}",
                action="Align the task artifacts with schemas/*.schema.json",
            )
        return ValidationResult.pass_(code=OK, detail="Task artifacts satisfy the declared schemas")
