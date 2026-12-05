"""Lane A: the KFN grouping algorithm. Pure Python, no Django imports.

Public interface (SPEC.md section 3). Other lanes import only these names.
"""

from .core import GroupingResult, derive_w, group_cost, group_round, group_sizes, total_cost

__all__ = ["GroupingResult", "derive_w", "group_cost", "group_round", "group_sizes", "total_cost"]
