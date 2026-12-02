"""Recovery rules shared by the dashboard, calendar, and workout engine."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Recovery:
    level: str
    reason: str
    urgent: bool = False


def recommend(check=None, recent=(), worst_effort=0):
    check = check or {}
    if check.get('warning'):
        return Recovery('Red', 'Stop exercising and seek immediate medical care for chest pain, fainting, severe dizziness, or unusual shortness of breath.', True)
    if check.get('ill') or check.get('pain') or check.get('fatigue', 0) >= 5 or check.get('soreness', 0) >= 5 or check.get('hours', 8) < 4:
        return Recovery('Red', 'Recovery takes priority today. Rest, or move gently only if comfortable. Seek medical advice for significant or persistent symptoms.')
    if not check:
        return Recovery('Yellow', 'Complete a recovery check-in to unlock the full plan. Until then, use an easier session.')
    if (check['hours'] < 7 or check['quality'] <= 2 or check['energy'] <= 2
            or check['soreness'] >= 3 or check['fatigue'] >= 3 or check['stress'] >= 4
            or worst_effort >= 5 or sum(bool(n) for n in recent[:3]) == 3):
        return Recovery('Yellow', 'Recovery signals suggest an easier session. Use fewer sets, longer rests, and comfortable walking.')
    return Recovery('Green', 'Your check-in and recent training support today’s planned workload.')
