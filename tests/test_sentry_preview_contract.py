import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_sdk_is_a_runtime_dependency() -> None:
    package = json.loads(read(WEB / "package.json"))
    assert package["dependencies"]["@sentry/nextjs"].startswith("^10.")


def test_no_literal_sentry_dsn_is_committed() -> None:
    changed = [
        WEB / "instrumentation-client.ts",
        WEB / "sentry.server.config.ts",
        WEB / "sentry.edge.config.ts",
        WEB / "instrumentation.ts",
        ROOT / "render.preview.yaml",
    ]
    literal_dsn = re.compile(r"https://[^\s@]+@[^\s]+sentry", re.IGNORECASE)
    assert all(not literal_dsn.search(read(path)) for path in changed)


def test_all_initializers_disable_default_pii_and_tracing() -> None:
    for name in (
        "instrumentation-client.ts",
        "sentry.server.config.ts",
        "sentry.edge.config.ts",
    ):
        content = read(WEB / name)
        assert "sendDefaultPii: false" in content
        assert "tracesSampleRate: 0" in content
        assert "delete event.request.cookies" in content
        assert "delete event.request.headers" in content
        assert "delete event.user.email" in content
        assert "delete event.user.ip_address" in content


def test_server_and_edge_use_server_only_dsn() -> None:
    for name in ("sentry.server.config.ts", "sentry.edge.config.ts"):
        content = read(WEB / name)
        assert "process.env.SENTRY_DSN" in content
        assert "NEXT_PUBLIC_SENTRY_DSN" not in content


def test_client_uses_only_public_dsn() -> None:
    content = read(WEB / "instrumentation-client.ts")
    assert "process.env.NEXT_PUBLIC_SENTRY_DSN" in content
    assert "process.env.SENTRY_DSN" not in content


def test_controlled_probe_is_exact_and_flushes() -> None:
    content = read(WEB / "instrumentation.ts")
    assert 'process.env.SENTRY_CONTROLLED_PROBE === "step-7-3"' in content
    assert 'scope.setTag("codex_probe", "step-7-3")' in content
    assert "Sentry.captureException" in content
    assert "await Sentry.flush(2_000)" in content
    assert "Sentry.captureRequestError" in content


def test_blueprint_defaults_probe_off_and_keeps_dsns_manual() -> None:
    content = read(ROOT / "render.preview.yaml")
    assert "key: SENTRY_DSN\n        sync: false" in content
    assert "key: NEXT_PUBLIC_SENTRY_DSN\n        sync: false" in content
    assert 'key: SENTRY_CONTROLLED_PROBE\n        value: "off"' in content


def test_docker_exposes_only_public_build_configuration() -> None:
    content = read(WEB / "Dockerfile")
    assert "ARG NEXT_PUBLIC_SENTRY_DSN" in content
    assert "ENV NEXT_PUBLIC_SENTRY_DSN=${NEXT_PUBLIC_SENTRY_DSN}" in content
    assert "ARG SENTRY_DSN" not in content

if __name__ == "__main__":
    tests = [
        test_sdk_is_a_runtime_dependency,
        test_no_literal_sentry_dsn_is_committed,
        test_all_initializers_disable_default_pii_and_tracing,
        test_server_and_edge_use_server_only_dsn,
        test_client_uses_only_public_dsn,
        test_controlled_probe_is_exact_and_flushes,
        test_blueprint_defaults_probe_off_and_keeps_dsns_manual,
        test_docker_exposes_only_public_build_configuration,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"PASS {len(tests)}/{len(tests)}")
