"""Noncurrent ECO-SERVICE full-payload intake candidate."""
from .contracts import ECOServiceIntakeError
from .intake import (candidate_interface_status, materialize_service_release, admit_service_release,
    resolve_service_profile, materialize_service_release_fixture, admit_service_release_fixture,
    resolve_service_profile_fixture)

__all__ = ["ECOServiceIntakeError", "candidate_interface_status", "materialize_service_release", "admit_service_release",
    "resolve_service_profile", "materialize_service_release_fixture", "admit_service_release_fixture", "resolve_service_profile_fixture"]
