"""Noncurrent exact-project-rate maintenance consumer Source candidate."""
from .adapter import consume_maintenance_consumer, consume_maintenance_consumer_fixture

__all__ = ["consume_maintenance_consumer", "consume_maintenance_consumer_fixture"]
