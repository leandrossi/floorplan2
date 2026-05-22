class PlannerError(Exception):
    """Base error for planner boundary failures."""


class PlannerValidationError(PlannerError):
    """Review or input validation failed."""


class PlannerProcessingError(PlannerError):
    """Floorplan processing pipeline failed."""


class PlannerArtifactError(PlannerError):
    """Artifact read/write/copy failed."""
