"""Uninstalled shared-calendar and ECO replacement Source candidate."""

from .schedule import (prepare_current_shared_schedule_source_candidate,
                       generate_shared_schedule_fixture)
from .consumer import (consume_current_replacement_candidate,
                       consume_replacement_fixture)

__all__ = ["prepare_current_shared_schedule_source_candidate",
           "generate_shared_schedule_fixture", "consume_current_replacement_candidate",
           "consume_replacement_fixture"]
