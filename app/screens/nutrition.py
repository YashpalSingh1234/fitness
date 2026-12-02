from app.config import MEALS
from app.screens.base import Page
from app.services.nutrition_service import MEAL_HELP
from app.services.progress_service import daily
from app.services.validation import number
from app.widgets.common import Meter, row


def nutrition_page(app):
    today = app.today()
    p = Page(app, 'Nutrition', f'{today:%A, %d %B} · Food values are estimates.')
    goal = daily(app.repo, today, today)
    meals = app.repo.meals(today)
    summary = p.card('Daily intake')
    for name, title, unit in (('calories', 'Calories', 'kcal'), ('protein', 'Protein', 'g'),
                              ('carbs', 'Carbohydrates', 'g'), ('fat', 'Fats', 'g')):
        consumed = sum(m[name] for m in meals)
        target = goal.get(name)
        suffix = ''
        if target:
            suffix = f' / {target[0]}–{target[1]}' if isinstance(target, tuple) else f' / {target:,}'
        p.text(summary, f'{title} · {consumed:,.0f}{suffix} {unit}', 15, bold=name in ('calories', 'protein'))
        if target:
            summary.add_widget(Meter(consumed / (target[0] if isinstance(target, tuple) else target), p.colors,
                                     'success' if name == 'protein' else 'accent'))
    if goal['bmr']:
        p.text(summary, f"Estimated BMR {goal['bmr']:,} kcal · TDEE {goal['tdee']:,} kcal", 13, 'muted')
        p.text(summary, f"Daily deficit · {goal['deficit']} kcal" if goal['deficit'] else 'Calorie estimate uses maintenance intake.', 13, 'muted')
    else:
        p.text(summary, 'Calorie estimates depend on your nutrition preferences in Profile.', 13, 'muted')
    p.text(summary, MEAL_HELP, 13, 'muted')
    p.button(summary, 'Log meal', lambda: app.show('log_meal'), 'primary', 'plus')

    hydration = p.card('Water')
    water = app.repo.water(today)
    p.text(hydration, f'{water:,} mL logged' + (f" · {goal['water']:,} mL goal" if goal['water'] else ''), 15)
    if goal['water']:
        hydration.add_widget(Meter(water / goal['water'], p.colors, 'blue'))
    p.button(hydration, 'Log water', lambda: app.show('water', 'nutrition'), icon='water-outline')
    for name in MEALS:
        part = p.card(name)
        entries = [meal for meal in meals if meal['meal'] == name]
        if not entries:
            p.text(part, 'No entries today.', 14, 'muted')
        for item in entries:
            p.text(part, f"{item['name']} · {item['grams']:g} g · {item['calories']:.0f} kcal", 15, bold=True)
            p.text(part, item['description'], 13, 'muted')
            p.button(part, 'Remove entry', lambda key=item['id']: app.confirm('Remove this entry?', 'This portion will be removed from today’s log.',
                     lambda: (app.repo.remove_meal(key), app.show('nutrition', animate=False))), 'quiet', 'trash-can-outline', height=40)
        p.button(part, 'Add to ' + name.lower(), lambda name=name: app.show('log_meal', name), icon='plus', height=44)
    return p


def meal_page(app, selection=None):
    p = Page(app, 'Log meal', 'Search the food library and choose a raw or cooked entry that matches your serving.',
             back=('Back to Nutrition', lambda: app.show('nutrition')))
    section = p.card()
    meal = p.choice(section, 'Meal', MEALS, selection)
    search = p.field(section, 'Search food', placeholder='Try dal, roti or paneer')
    p.button(section, 'Add custom food', lambda: app.show('custom_food', meal.text), icon='plus')
    results = p.card()
    def update(*_):
        results.clear_widgets()
        foods = [f for f in app.repo.rows('SELECT * FROM food_database ORDER BY name,description')
                 if search.text.strip().casefold() in (f['name'] + ' ' + f['description']).casefold()]
        if not foods:
            p.text(results, 'No matching foods.', 14, 'muted')
        for food in foods:
            p.button(results, food['name'], lambda key=food['id']: app.show('portion', (meal.text, key)), height=42)
            p.text(results, f"{food['description']} · {food['calories']:g} kcal / 100 g", 13, 'muted')
    search.bind(text=update)
    update()
    return p


def portion_page(app, args):
    meal, key = args
    food = app.repo.one('SELECT * FROM food_database WHERE id=?', (key,))
    p = Page(app, food['name'], f"{meal} · {food['description']}", back=('Back to foods', lambda: app.show('log_meal', meal)))
    section = p.card('Your portion')
    grams = p.field(section, 'Portion weight · grams', 100, numeric=True)
    estimate = p.text(section, '', 14, 'muted')
    def preview(*_):
        from app.services.nutrition_service import portion
        try:
            values = portion(food, number(grams.text, 'Portion weight', 1, 2000))
            estimate.text = f"Est. {values['calories']:.0f} kcal · {values['protein']:.1f} g protein · {values['carbs']:.1f} g carbs · {values['fat']:.1f} g fat"
        except ValueError:
            estimate.text = 'Enter a portion in grams.'
    grams.bind(text=preview)
    preview()
    def save():
        app.repo.log_food(app.today(), meal, key, grams.text)
        app.show('nutrition')
        app.message('Meal logged.')
    p.button(section, 'Log portion', save, 'primary', 'check')
    return p


def custom_food_page(app, meal):
    p = Page(app, 'Add custom food', 'Enter nutrition estimates per 100 g.',
             back=('Back to foods', lambda: app.show('log_meal', meal)))
    pane = p.card()
    name = p.field(pane, 'Food name')
    description = p.field(pane, 'Preparation or description (e.g. cooked)')
    titles = ('Calories · kcal', 'Protein · g', 'Carbohydrates · g', 'Fats · g')
    fields = [p.field(pane, title, numeric=True) for title in titles]
    def save():
        values = [number(field.text, title, 0, 1000 if index == 0 else 100)
                  for index, (title, field) in enumerate(zip(titles, fields))]
        key = app.repo.add_food(name.text, description.text, *values)
        app.show('portion', (meal, key))
    p.button(pane, 'Save custom food', save, 'primary', 'check')
    return p


def water_page(app, parent='nutrition'):
    p = Page(app, 'Log water', back=('Back', lambda: app.show(parent)))
    section = p.card()
    p.text(section, f"{app.repo.water(app.today()):,} mL logged today", 16, bold=True)
    def save(value):
        app.repo.add_water(app.today(), value)
        app.show(parent)
        app.message('Water logged.')
    section.add_widget(row(*(p.button(None, f'+{ml} mL', lambda ml=ml: save(ml)) for ml in (250, 500, 750)), height=48))
    amount = p.field(section, 'Custom amount · mL', numeric=True)
    p.button(section, 'Log amount', lambda: save(amount.text), 'primary', 'water-plus-outline')
    return p
