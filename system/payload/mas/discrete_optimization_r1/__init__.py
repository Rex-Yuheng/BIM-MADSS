"""Optional external-wall example; routine formal execution stays disabled."""
from .contracts import Budget, OptimizationError, OptimizationInputBundle, external_wall_example_input
from .engine import OptimizationDriver

FORMAL_SEARCH_RUNTIME_ENABLED = False

__all__ = ['Budget', 'OptimizationError', 'OptimizationInputBundle', 'OptimizationDriver',
           'FORMAL_SEARCH_RUNTIME_ENABLED', 'external_wall_example_input']
