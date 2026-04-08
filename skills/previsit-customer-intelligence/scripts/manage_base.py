from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Any

from pci_types import BASE_SCHEMA, DEFAULT_SETTINGS_ROW, compact_json


def unwrap_data(payload: dict[str, Any]) -> dict[str, Any]:
    if "data" in payload and isinstance(payload["data"], dict):
        return payload["data"]
    return payload


def run_lark_cli(args: list[str]) -> dict[str, Any]:
    command = ["lark-cli", *args]
    last_error = "unknown lark-cli error"
    for attempt in range(5):
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        stdout = completed.stdout.strip()
        stderr = completed.stderr.strip() or stdout or "unknown lark-cli error"
        if completed.returncode == 0:
            if not stdout:
                return {}
            return json.loads(stdout)
        last_error = stderr
        if "limited" not in stderr and "retry_after" not in stderr:
            break
        time.sleep(2 + attempt * 2)
    raise RuntimeError(f"lark-cli failed: {' '.join(command)}\n{last_error}")


def create_base(base_name: str) -> dict[str, Any]:
    return run_lark_cli(["base", "+base-create", "--name", base_name, "--time-zone", "Asia/Shanghai"])


def list_tables(base_token: str) -> list[dict[str, Any]]:
    payload = unwrap_data(run_lark_cli(["base", "+table-list", "--base-token", base_token]))
    return payload.get("items") or payload.get("tables") or []


def create_table(base_token: str, table_name: str, spec: dict[str, Any]) -> dict[str, Any]:
    del spec
    return run_lark_cli(["base", "+table-create", "--base-token", base_token, "--name", table_name])


def delete_table(base_token: str, table_id_or_name: str) -> dict[str, Any]:
    return run_lark_cli(
        [
            "base",
            "+table-delete",
            "--base-token",
            base_token,
            "--table-id",
            table_id_or_name,
            "--yes",
        ]
    )


def list_fields(base_token: str, table_id_or_name: str) -> list[dict[str, Any]]:
    payload = unwrap_data(run_lark_cli(["base", "+field-list", "--base-token", base_token, "--table-id", table_id_or_name, "--limit", "200"]))
    return payload.get("items") or payload.get("fields") or []


def create_field(base_token: str, table_id_or_name: str, field_spec: dict[str, Any]) -> dict[str, Any]:
    return run_lark_cli(
        [
            "base",
            "+field-create",
            "--base-token",
            base_token,
            "--table-id",
            table_id_or_name,
            "--json",
            compact_json(field_spec),
        ]
    )


def list_records(base_token: str, table_id_or_name: str) -> list[dict[str, Any]]:
    payload = unwrap_data(run_lark_cli(["base", "+record-list", "--base-token", base_token, "--table-id", table_id_or_name, "--limit", "200"]))
    return payload.get("items") or payload.get("records") or []


def find_record_id(base_token: str, table_id_or_name: str, field_name: str, expected_value: str) -> str | None:
    for record in list_records(base_token, table_id_or_name):
        fields = record.get("fields", {})
        if str(fields.get(field_name, "")) == str(expected_value):
            return record.get("record_id") or record.get("id")
    return None


def upsert_record(base_token: str, table_id_or_name: str, unique_field: str, values: dict[str, Any]) -> dict[str, Any]:
    record_id = find_record_id(base_token, table_id_or_name, unique_field, values[unique_field])
    args = ["base", "+record-upsert", "--base-token", base_token, "--table-id", table_id_or_name]
    if record_id:
        args.extend(["--record-id", record_id])
    args.extend(["--json", compact_json(values)])
    return run_lark_cli(args)


def ensure_base_schema(base_name: str, base_token: str | None = None) -> dict[str, Any]:
    created_base = False
    base_payload: dict[str, Any] = {}
    if base_token:
        base_payload = {"base_token": base_token, "base": {"base_token": base_token}}
    else:
        created_base = True
        base_payload = create_base(base_name)
        base = unwrap_data(base_payload).get("base", {})
        base_token = base.get("base_token") or base.get("app_token") or base_payload.get("base_token")
    if not base_token:
        raise RuntimeError("Failed to resolve base token from lark-cli response.")

    existing_tables = list_tables(base_token)
    existing_table_names = {table.get("name") or table.get("table_name") for table in existing_tables}
    created_tables: list[str] = []
    for table_name, spec in BASE_SCHEMA.items():
        if table_name in existing_table_names:
            pass
        else:
            create_table(base_token, table_name, spec)
            created_tables.append(table_name)
            time.sleep(0.3)
        field_names = {field.get("name") or field.get("field_name") for field in list_fields(base_token, table_name)}
        managed_fields = [spec["primary_field"], *spec["fields"]]
        for field_spec in managed_fields:
            if field_spec["name"] in field_names:
                continue
            create_field(base_token, table_name, field_spec)
            time.sleep(0.3)

    existing_tables = list_tables(base_token)
    default_table = next(
        (
            table
            for table in existing_tables
            if (table.get("name") or table.get("table_name")) == "数据表"
        ),
        None,
    )
    if default_table and len(existing_tables) > len(BASE_SCHEMA):
        delete_table(base_token, default_table.get("table_id") or default_table.get("id") or "数据表")

    settings_summary = upsert_record(base_token, "settings", "setting_key", DEFAULT_SETTINGS_ROW)
    base = unwrap_data(base_payload).get("base", base_payload.get("base", {}))
    return {
        "created_base": created_base,
        "base_token": base_token,
        "base_url": base.get("url", ""),
        "created_tables": created_tables,
        "seeded_settings": bool(settings_summary),
    }


def write_customer_payload(base_token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return upsert_record(base_token, "customers", "customer_key", payload)


def write_run_payload(base_token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return upsert_record(base_token, "search_runs", "run_id", payload)


def write_raw_results(base_token: str, payloads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [upsert_record(base_token, "raw_results", "raw_result_key", payload) for payload in payloads]


def write_events(base_token: str, payloads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [upsert_record(base_token, "events", "event_id", payload) for payload in payloads]


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap or inspect the Previsit Customer Intelligence Base.")
    parser.add_argument("--base-name", default="Previsit Customer Intelligence", help="Base name when creating a new Base.")
    parser.add_argument("--base-token", help="Existing Base token. If omitted, a new Base is created.")
    parser.add_argument("--create", action="store_true", help="Create or ensure the Base schema and print the summary.")
    parser.add_argument("--output", help="Optional output path.")
    args = parser.parse_args()

    if not args.create:
        raise SystemExit("Use --create to bootstrap or ensure the Base schema.")

    payload = ensure_base_schema(args.base_name, args.base_token)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        return
    print(rendered)


if __name__ == "__main__":
    main()
