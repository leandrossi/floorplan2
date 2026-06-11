from __future__ import annotations

from collections.abc import Iterable

PUBLIC_PROCESSING_ERROR_MESSAGE = (
    "We couldn't analyze this floorplan. Please try a clearer PNG, JPG, or PDF, "
    "or use the drawing option to continue."
)
PUBLIC_EXTERNAL_WORKFLOW_MESSAGE = (
    "The floorplan analysis service is temporarily unavailable. Please try again "
    "in a few minutes, upload a clearer file, or use the drawing option to continue."
)

_EXTERNAL_WORKFLOW_MARKERS = (
    "roboflow",
    "serverless.roboflow.com",
    "inference_sdk",
    "run_workflow",
    "workflow",
)
_INTERNAL_ERROR_MARKERS = (
    "traceback",
    'file "',
    "/site-packages/",
    "/home/",
    "requests.exceptions.",
    "httpcallerrorerror",
    "internal server error for url",
)


def classify_processing_error(error: object) -> tuple[str, str]:
    raw = str(error or "").strip()
    if _contains(raw, _EXTERNAL_WORKFLOW_MARKERS):
        return "external_workflow_unavailable", PUBLIC_EXTERNAL_WORKFLOW_MESSAGE
    if not raw or _contains(raw, _INTERNAL_ERROR_MARKERS):
        return "processing_error", PUBLIC_PROCESSING_ERROR_MESSAGE
    return "processing_failed", raw


def public_planner_error_message(error_code: str | None, error_message: str | None) -> str | None:
    if error_message is None or not error_message.strip():
        if error_code == "external_workflow_unavailable":
            return PUBLIC_EXTERNAL_WORKFLOW_MESSAGE
        if error_code:
            return PUBLIC_PROCESSING_ERROR_MESSAGE
        return None
    if _contains(error_message, _EXTERNAL_WORKFLOW_MARKERS) or error_code == "external_workflow_unavailable":
        return PUBLIC_EXTERNAL_WORKFLOW_MESSAGE
    if _contains(error_message, _INTERNAL_ERROR_MARKERS):
        return PUBLIC_PROCESSING_ERROR_MESSAGE
    return error_message


def _contains(value: str, markers: Iterable[str]) -> bool:
    lowered = value.lower()
    return any(marker in lowered for marker in markers)
