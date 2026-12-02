"""Double progression for completed, comparable workouts."""
from math import ceil


def next_target(exercise, history, *, working_sets, ready, allow_increase, reserve, increment=0):
    low, high = exercise.low, exercise.high
    if not history:
        return None, low
    last_weight = min(s['weight'] for s in history)
    if not ready:
        return last_weight, low
    reps = min(s['reps'] for s in history)
    target = max(low, min(high, reps + 1))
    all_at_top = len(history) >= working_sets and all(
        s['weight'] == last_weight and s['reps'] >= high and s['rir'] >= reserve
        and s['difficulty'] <= 3 and s['form'] for s in history
    )
    # For assisted movements, a higher machine setting gives more assistance.
    assisted = 'assisted' in exercise.name.lower()
    if allow_increase and all_at_top and last_weight > 0 and 'seconds' not in exercise.unit and exercise.equipment and not assisted:
        candidate = ceil((last_weight * 1.025 - 1e-9) / increment) * increment if increment else round(last_weight * 1.025, 2)
        if last_weight < candidate <= last_weight * 1.05:
            return round(candidate, 2), low
    return last_weight, target
