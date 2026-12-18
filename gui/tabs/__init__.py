"""One module per tab. Each exposes a single ``ttk.Frame`` subclass."""
from .api import ApiTab
from .defects import DefectsTab
from .overview import OverviewTab
from .tests import TestsTab

__all__ = ["ApiTab", "DefectsTab", "OverviewTab", "TestsTab"]
