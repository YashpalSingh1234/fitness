from datetime import date

from app.catalog import EXERCISES
from app.screens.base import Page
from app.services import timer_service as timer
from app.widgets.common import Meter, Movement, checkline, row


def active_page(app):
    session = app.active_session
    if not session:
        return Page(app, 'Workout saved', back=('Back to Today', lambda: app.show('today')))
    plan, state = session['plan'], session['state']
    item = app.workout.item(session)
    p = Page(app, plan['title'], f"{plan['slot'].title()} · {date.fromisoformat(session['day']):%a, %d %b}",
             back=('Back to Today', lambda: app.show('today')))
    if state['stage'] == 'confirm_cardio':
        pane = p.card('Cardio timer complete')
        seconds = timer.elapsed(state['overall'], state['timer_ended'])
        p.text(pane, f'Workout time · {timer.clock(seconds)}', 16, 'muted')
        p.button(pane, 'Finish Workout', lambda: app.workout_action('finish'), 'primary', 'check')
        p.button(pane, 'Save as partial', lambda: app.workout_action('interrupt'), icon='stop')
        return p
    e = EXERCISES[item['name']]
    summary = p.card()
    elapsed = p.text(summary, '', 22, bold=True)
    summary.add_widget(Meter(app.workout.progress(session), p.colors, 'success'))
    p.text(summary, f"Movement {state['item'] + 1} / {len(plan['items'])}", 14, 'muted')
    panel = p.card(e.name)
    panel.add_widget(Movement(e.motion, p.colors))
    p.text(panel, e.instructions, 14, 'muted')
    p.button(panel, 'Exercise guide', lambda: app.show('exercise', (e.name, ('active', None))), icon='information-outline')

    controls = p.card()
    time_text = p.text(controls, '', 19, 'accent', True)
    stage = state['stage']
    paused = state['paused']

    def refresh():
        now = app.workout.now()
        live = app.active_session['state'] if app.active_session else state
        elapsed.text = 'Workout clock  ·  ' + timer.clock(timer.elapsed(live['overall'], now))
        if live['paused']:
            time_text.text = 'Paused'
        elif live['countdown']:
            remaining = timer.remaining(live['countdown'], live['duration'], now)
            side = f" · Side {1 if remaining > item['seconds'] else 2}/2" if item['sides'] == 2 and live['stage'] == 'work' else ''
            time_text.text = ('Rest' if live['stage'] == 'rest' else 'Move') + '  ·  ' + timer.clock(remaining) + side
        elif live['stage'] == 'confirm':
            time_text.text = 'Timer complete'
        elif plan['slot'] == 'morning':
            time_text.text = f"Target  ·  {timer.clock(item['seconds'])}"
        else:
            time_text.text = f"Set {live['set'] + 1} / {item['sets']}"
    p.refresh_timer = refresh
    refresh()

    if not paused:
        if stage == 'rest':
            controls.add_widget(row(p.button(None, 'Skip rest', lambda: app.workout_action('rest'), icon='skip-next'),
                                    p.button(None, '+30 seconds', lambda: app.workout_action('rest', add=True), icon='timer-plus-outline'),
                                    height=48))
        if stage == 'ready' and item['seconds']:
            p.button(controls, 'Start movement timer', lambda: app.workout_action('begin_timer'), 'primary', 'timer-outline')
        if plan['slot'] == 'evening':
            suffix = ('seconds per side' if item['sides'] > 1 else item['unit'])
            p.text(controls, f"Target · {item['target']} {suffix} · Keep {item['reserve']} reps in reserve", 14, 'muted')
            suggested = item['suggested_weight']
            p.text(controls, f"Suggested load · {suggested:g} kg" if suggested is not None else
                   ('Suggested load · Choose a light, controlled starting load' if e.equipment else 'Suggested load · Bodyweight'),
                   14, 'muted')
            if item['previous']:
                entries = ', '.join(f"{s['weight']:g} kg × {s['reps']} ({s['rir']} RIR)" for s in item['previous'])
                p.text(controls, 'Previous · ' + entries, 14, 'muted')
            if stage in ('ready', 'confirm'):
                current = app.repo.one('SELECT weight,rir,difficulty FROM set_logs WHERE session_id=? AND item=? ORDER BY set_no DESC LIMIT 1',
                                       (session['id'], state['item']))
                load = suggested if suggested is not None else (0 if not e.equipment else None)
                weight = p.field(controls, 'Weight used · kg (0 for bodyweight)', current['weight'] if current else load, numeric=True)
                reps = p.field(controls, 'Actual ' + suffix, item['target'], numeric=True)
                difficulty = p.choice(controls, 'Difficulty', ('1', '2', '3', '4', '5'), current['difficulty'] if current else 3)
                p.text(controls, '1 = easy · 5 = very hard', 13, 'muted')
                rir = p.field(controls, 'Actual reps in reserve', current['rir'] if current else item['reserve'], numeric=True)
                correct, form = checkline('All repetitions were controlled', p.colors)
                controls.add_widget(correct)
                p.button(controls, 'Complete Set', lambda: app.workout_action('complete_set',
                         {'weight': weight.text, 'reps': reps.text, 'rir': rir.text, 'difficulty': difficulty.text, 'form': form.active}),
                         'primary', 'check')
        if stage not in ('rest', 'finished'):
            p.button(controls, 'Skip Exercise', lambda: app.workout_action('skip'), icon='skip-next')
        choices = app.workout.alternatives(session, app.repo.profile().get('equipment', []))
        if choices:
            p.button(controls, 'Replace Exercise', lambda: app.show('replace'), icon='swap-horizontal')

    p.button(p.body, 'Resume Workout' if paused else 'Pause Workout', lambda: app.workout_action('toggle_pause'),
             icon='play' if paused else 'pause')
    p.button(p.body, 'Finish Workout', lambda: app.confirm('Finish workout?', 'Completed sets and cardio blocks will be saved.',
             lambda: app.workout_action('finish')), 'danger', 'stop')
    return p


def replace_page(app):
    p = Page(app, 'Replace exercise', 'Choose a movement using your available equipment.',
             back=('Back to workout', lambda: app.show('active')))
    section = p.card()
    choices = app.workout.alternatives(app.active_session, app.repo.profile().get('equipment', []))
    if not choices:
        p.text(section, 'Replacement is available before you start an exercise.', 14, 'muted')
    for name in choices:
        p.button(section, name, lambda name=name: app.workout_action('replace', name, app.repo.profile()), icon='swap-horizontal')
    return p
