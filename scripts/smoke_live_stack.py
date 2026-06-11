#!/usr/bin/env python3
"""Integration smoke against a running API + web stack (local Docker or cloud)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PLAN = ROOT / "workspaces/session_e068cd9b74df406c86afd28d439cfe60/input/Floorplan2.png"

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
)


def step(label: str) -> None:
    print(f"\n==> {label}")


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def wait_for(client: httpx.Client, url: str, *, label: str, timeout_s: int = 180) -> httpx.Response:
    deadline = time.time() + timeout_s
    last_error = ""
    while time.time() < deadline:
        try:
            response = client.get(url)
            if response.status_code < 500:
                return response
            last_error = f"HTTP {response.status_code}"
        except httpx.HTTPError as exc:
            last_error = str(exc)
        time.sleep(2)
    fail(f"Timed out waiting for {label} at {url}: {last_error}")
    raise AssertionError


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test a live floorplan stack")
    parser.add_argument("--api-url", default=os.getenv("API_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--web-url", default=os.getenv("WEB_URL", "http://127.0.0.1:3000"))
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--admin-token", default=os.getenv("ADMIN_API_TOKEN", ""))
    parser.add_argument("--skip-planner", action="store_true")
    parser.add_argument("--planner-timeout", type=int, default=300)
    args = parser.parse_args()

    api = args.api_url.rstrip("/")
    web = args.web_url.rstrip("/")

    with httpx.Client(timeout=60.0) as client:
        step("API health")
        health = wait_for(client, f"{api}/health", label="API health")
        payload = health.json()
        if payload.get("status") != "ok":
            fail(f"Unexpected health payload: {payload}")

        step("Web routes")
        for path in ("/", "/cliente-final", "/vendedor-alarmas", "/admin/login"):
            response = wait_for(client, f"{web}{path}", label=path)
            if response.status_code >= 400:
                fail(f"{path} returned {response.status_code}")

        step("Create self-serve project")
        created = client.post(f"{api}/api/projects", json={"entry_context": "self_serve"})
        if created.status_code not in {200, 201}:
            fail(f"POST /api/projects -> {created.status_code}: {created.text}")
        project_id = created.json()["project_id"]

        step("Upload floorplan")
        if args.plan.is_file():
            plan_bytes = args.plan.read_bytes()
            filename = args.plan.name
            content_type = "image/png" if filename.lower().endswith(".png") else "image/jpeg"
        else:
            plan_bytes = PNG_BYTES
            filename = "plan.png"
            content_type = "image/png"
            print(f"Warning: plan not found at {args.plan}, using 1x1 PNG")

        upload = client.post(
            f"{api}/api/projects/{project_id}/floorplan-uploads",
            files={"file": (filename, plan_bytes, content_type)},
        )
        if upload.status_code not in {200, 201}:
            fail(f"Upload failed: {upload.status_code} {upload.text}")
        upload_body = upload.json()
        if upload_body["validation_status"] != "valid":
            fail(f"Upload invalid: {upload_body}")

        if args.skip_planner:
            print("Skipping planner run (--skip-planner)")
            print("\nPASS: live stack smoke (without planner)")
            return 0

        step("Start planner run")
        run = client.post(
            f"{api}/api/projects/{project_id}/planner-runs",
            json={"floorplan_upload_id": upload_body["floorplan_upload_id"]},
            timeout=args.planner_timeout,
        )
        if run.status_code not in {200, 201}:
            fail(f"Planner run failed: {run.status_code} {run.text}")
        run_body = run.json()
        run_id = run_body["planner_run_id"]

        if run_body["status"] not in {"succeeded", "running", "queued"}:
            fail(f"Planner run terminal failure: {json.dumps(run_body, indent=2)}")

        if run_body["status"] != "succeeded":
            step("Poll planner run")
            deadline = time.time() + args.planner_timeout
            while time.time() < deadline:
                polled = client.get(f"{api}/api/planner-runs/{run_id}")
                if polled.status_code != 200:
                    fail(f"Poll failed: {polled.status_code} {polled.text}")
                run_body = polled.json()
                if run_body["status"] in {"succeeded", "failed", "cancelled"}:
                    break
                time.sleep(2)
            if run_body["status"] != "succeeded":
                fail(f"Planner run did not succeed: {json.dumps(run_body, indent=2)}")

        step("Resume project after planner")
        resumed = client.get(f"{api}/api/projects/{project_id}")
        if resumed.status_code != 200:
            fail(f"Resume failed: {resumed.status_code}")
        resumed_body = resumed.json()
        if resumed_body["status"] != "review":
            fail(f"Expected review status, got: {resumed_body['status']}")
        if not resumed_body.get("available_artifacts"):
            fail("No artifacts available after planner success")

        if args.admin_token:
            step("Admin catalog")
            admin_headers = {"X-Admin-Token": args.admin_token}
            catalog = client.get(f"{api}/api/admin/catalog", headers=admin_headers)
            if catalog.status_code != 200:
                fail(f"Admin catalog failed: {catalog.status_code} {catalog.text}")
            products = catalog.json().get("products", [])
            if not products:
                fail("Admin catalog is empty; run scripts/seed_api_catalog.py")

        print("\nPASS: live stack smoke")
        print(f"project_id={project_id}")
        print(f"planner_run_id={run_id}")
        print(f"artifacts={len(resumed_body['available_artifacts'])}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
