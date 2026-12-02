"""Conservative opt-in energy estimates and food portion calculations."""
ACTIVITY = {'Mostly sedentary': 1.20, 'Lightly active': 1.375, 'Moderately active': 1.55, 'Very active': 1.725}
MEAL_HELP = 'Affordable protein options include besan, dal, chana and soya chunks.'


def targets(profile, current_weight=None):
    weight = current_weight or profile.get('weight')
    height, age = profile.get('height'), profile.get('age')
    variant = profile.get('formula')
    estimated = {'bmr': None, 'tdee': None, 'calories': None, 'protein': None, 'deficit': 0, 'eligible': False,
                 'water': profile.get('water_target')}
    if not (profile.get('nutrition_opt_in') and age and 19 <= age <= 78 and height and weight):
        return estimated
    bmi = weight / (height / 100) ** 2
    if not 18.5 <= bmi <= 40:
        return estimated
    estimated['protein'] = (round(weight * 1.6), round(weight * 2))
    if variant not in ('Female coefficient', 'Male coefficient') or profile.get('activity') not in ACTIVITY:
        return estimated
    bmr = 10 * weight + 6.25 * height - 5 * age + (5 if variant == 'Male coefficient' else -161)
    tdee = bmr * ACTIVITY[profile['activity']]
    goal = profile.get('target_weight')
    goal_bmi = goal / (height / 100) ** 2 if goal else None
    # Withhold a deficit when a healthy weight goal or energy floor cannot be established.
    eligible = bool(bmi >= 25 and goal and goal < weight and goal_bmi >= 20 and tdee >= 1700)
    deficit = min(500, max(0, int(profile.get('deficit') or 0))) if eligible else 0
    if deficit and tdee - deficit < max(1500, bmr):
        deficit = 0
    estimated.update(bmr=round(bmr), tdee=round(tdee), calories=round(tdee - deficit),
                     deficit=deficit, eligible=eligible)
    return estimated


def portion(food, grams):
    return {key: round(food[key] * grams / 100, 2) for key in ('calories', 'protein', 'carbs', 'fat')}
