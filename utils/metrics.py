"""Deterministic impact calculations for the interactive habit simulator."""

from dataclasses import dataclass

KG_CO2_ABSORBED_PER_TREE_YEAR = 21.77
WEEKS_PER_YEAR = 52.0


@dataclass(frozen=True)
class SimulatedImpact:
    """Calculated exposure and emission savings for selected habits."""

    active_exposure_pct: int
    active_weekly_co2_kg: float
    annual_trees_equivalent: float
    completion_ratio: float


def _bound_ratio(selected: int, total: int) -> float:
    """Return selection ratio clamped between 0.0 and 1.0."""
    return min(max(selected / total, 0.0), 1.0) if total > 0 else 0.0


def calculate_simulated_impact(
    max_exposure_pct: int,
    max_weekly_co2_kg: float,
    exposure_habits_selected: int,
    exposure_habits_total: int,
    emission_swaps_selected: int,
    emission_swaps_total: int,
) -> SimulatedImpact:
    """Scale exposure and CO2 savings proportionally based on user-selected habits.

    Args:
        max_exposure_pct: Maximum personal PM2.5 exposure reduction percentage.
        max_weekly_co2_kg: Maximum weekly household CO2 avoided in kilograms.
        exposure_habits_selected: Number of exposure-reduction habits toggled on.
        exposure_habits_total: Total available exposure-reduction habits.
        emission_swaps_selected: Number of emission-cutting swaps toggled on.
        emission_swaps_total: Total available emission-cutting swaps.

    Returns:
        SimulatedImpact containing proportional savings and annual tree equivalent.
    """
    exp_ratio = _bound_ratio(exposure_habits_selected, exposure_habits_total)
    co2_ratio = _bound_ratio(emission_swaps_selected, emission_swaps_total)
    active_co2 = round(max_weekly_co2_kg * co2_ratio, 1)
    total_items = exposure_habits_total + emission_swaps_total
    selected_items = exposure_habits_selected + emission_swaps_selected

    annual_trees = round((active_co2 * WEEKS_PER_YEAR) / KG_CO2_ABSORBED_PER_TREE_YEAR, 1)
    return SimulatedImpact(
        active_exposure_pct=round(max_exposure_pct * exp_ratio),
        active_weekly_co2_kg=active_co2,
        annual_trees_equivalent=annual_trees,
        completion_ratio=round(selected_items / total_items, 2) if total_items > 0 else 0.0,
    )
