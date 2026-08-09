#!/usr/bin/env python3
from pathlib import Path
import sys
import yaml

root = Path(__file__).resolve().parents[1]
path = root / "render.preview.yaml"
data = yaml.safe_load(path.read_text())

services = {service["name"]: service for service in data.get("services", [])}
databases = {database["name"]: database for database in data.get("databases", [])}
expected_services = {"floorplan2-preview-api", "floorplan2-preview-web"}
assert set(services) == expected_services, "preview must contain exactly the API and web services"
assert set(databases) == {"floorplan2-preview-db"}, "preview must contain exactly one isolated database"
assert all(service.get("plan") == "free" for service in services.values()), "preview services must use the free plan"
assert databases["floorplan2-preview-db"].get("plan") == "free", "preview database must use the free plan"
assert databases["floorplan2-preview-db"].get("ipAllowList") == [], "preview database must block external access"
assert all(service.get("autoDeployTrigger") == "off" for service in services.values()), "preview auto-deploy must be off"

api_env = {item.get("key"): item for item in services["floorplan2-preview-api"]["envVars"]}
web_env = {item.get("key"): item for item in services["floorplan2-preview-web"]["envVars"]}
assert api_env["APP_ENV"].get("value") == "preview"
assert api_env["PAYMENT_PROVIDER"].get("value") == "manual"
assert api_env["EMAIL_PROVIDER"].get("value") == "logging"
assert api_env["ASSISTANT_ENABLED"].get("value") == "false"
assert api_env["ADMIN_API_TOKEN"].get("generateValue") is True
assert api_env["ARTIFACT_ACCESS_SECRET"].get("generateValue") is True
assert api_env["DATABASE_URL"].get("fromDatabase", {}).get("name") == "floorplan2-preview-db"
assert web_env["NEXT_PUBLIC_API_BASE_URL"].get("value") == "/api"
assert web_env["API_UPSTREAM_HOST"].get("value") == "127.0.0.1:8000"
assert web_env["API_UPSTREAM_PROTOCOL"].get("value") == "http"
assert web_env["APP_ENV"].get("value") == "preview"
assert web_env["PAYMENT_PROVIDER"].get("value") == "manual"
assert web_env["EMAIL_PROVIDER"].get("value") == "logging"
assert web_env["ASSISTANT_ENABLED"].get("value") == "false"
assert web_env["RUN_MIGRATIONS"].get("value") == "false"
assert web_env["ADMIN_API_TOKEN"].get("generateValue") is True
assert web_env["ARTIFACT_ACCESS_SECRET"].get("generateValue") is True
assert web_env["DATABASE_URL"].get("fromDatabase", {}).get("name") == "floorplan2-preview-db"

serialized = path.read_text().lower()
for forbidden in ("stripe_secret", "openai_api", "smtp_password", "roboflow_api"):
    assert forbidden not in serialized, f"preview blueprint must not request {forbidden}"

print("Preview blueprint validation passed: embedded web API, 2 free services, 1 isolated free database, no production integrations.")
