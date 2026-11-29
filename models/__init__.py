"""Domain data schemas for Urban Air Quality Assistant."""

from models.schemas import (
    AirQualityActionPlan as AirQualityActionPlan,
)
from models.schemas import (
    AirQualitySnapshot as AirQualitySnapshot,
)
from models.schemas import (
    DailyRoutineItem as DailyRoutineItem,
)
from models.schemas import (
    IndoorHackItem as IndoorHackItem,
)
from models.schemas import (
    SustainableSwapItem as SustainableSwapItem,
)
from models.schemas import (
    UserProfile as UserProfile,
)

__all__ = [
    "AirQualityActionPlan",
    "AirQualitySnapshot",
    "DailyRoutineItem",
    "IndoorHackItem",
    "SustainableSwapItem",
    "UserProfile",
]
