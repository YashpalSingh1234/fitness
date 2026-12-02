"""Workout execution and atomic persistence of the timer state and each completed set."""
from copy import deepcopy
from datetime import date
import sqlite3
import time

from app.catalog import EXERCISES, Phase
from app.database.connection import dump
from app.services import timer_service as timer
from app.services.validation import number
from app.services.workout_engine import available, strength_item
from app.services.recommendation_engine import Recovery


class Workout:
    def __init__(self, repository, now=time.time):
        self.repo = repository
        self.now = now

    def start(self, plan, today):
        if not plan or plan['date'] != today.isoformat():
            raise ValueError('Only today’s plan can be started.')
        if not plan['items']:
            raise ValueError('Today’s plan calls for rest.')
        with self.repo.db:
            current = self.repo.session()
            if current:
                if current['day'] == plan['date'] and current['slot'] == plan['slot']:
                    return current
                raise ValueError('Finish or resume your existing session first.')
            if self.repo.session(day=today, slot=plan['slot']):
                raise ValueError('This session has already been logged.')
            now = self.now()
            state = {'item': 0, 'set': 0, 'skipped': 0, 'stage': 'ready', 'duration': 0,
                     'overall': timer.new(now), 'countdown': None, 'paused': False}
            try:
                row = self.repo.db.execute("""INSERT INTO workout_sessions(day,slot,status,plan,state,started)
                    VALUES(?,?,'active',?,?,?)""", (plan['date'], plan['slot'], dump(plan), dump(state), now))
            except sqlite3.IntegrityError:
                raise ValueError('Another session is already open or logged.') from None
            return self.repo.session(key=row.lastrowid)

    def mutate(self, session, action, *args, **kwargs):
        if not session or session['status'] != 'active':
            raise ValueError('Open an active workout first.')
        working = deepcopy(session)
        with self.repo.db:
            self.repo.db.execute('BEGIN IMMEDIATE')
            latest = self.repo.session(key=session['id'])
            if latest['revision'] != session['revision'] or latest['status'] != 'active':
                raise ValueError('This workout was updated. Reopen it to continue.')
            action(working, *args, **kwargs)
            self.repo.db.execute('''UPDATE workout_sessions SET state=?,plan=?,status=?,ended=?,elapsed=?,
                revision=revision+1 WHERE id=?''',
                (dump(working['state']), dump(working['plan']), working['status'], working['ended'],
                 working['elapsed'], working['id']))
        return self.repo.session(key=working['id'])

    @staticmethod
    def item(session):
        index = session['state']['item']
        items = session['plan']['items']
        return items[index] if index < len(items) else None

    def progress(self, session):
        items = session['plan']['items']
        total = sum(item['sets'] for item in items)
        if session['slot'] == 'morning':
            sql = 'SELECT COUNT(*) AS done FROM cardio_logs WHERE session_id=?'
        else:
            sql = 'SELECT COUNT(*) AS done FROM set_logs WHERE session_id=?'
        done = self.repo.one(sql, (session['id'],))['done']
        return done / total if total else 0

    @staticmethod
    def _stage(state, kind, duration=0, when=None):
        state.update(stage=kind, duration=duration, countdown=timer.new(when) if duration else None)

    def begin_timer(self, session):
        def action(s):
            state = s['state']
            item = self.item(s)
            if state['paused'] or state['stage'] != 'ready' or not item['seconds']:
                raise ValueError('The timer is unavailable at this point.')
            self._stage(state, 'work', item['seconds'] * item['sides'], self.now())
        return self.mutate(session, action)

    def toggle_pause(self, session):
        def action(s):
            state = s['state']
            now = self.now()
            apply = timer.resume if state['paused'] else timer.pause
            for watch in (state['overall'], state['countdown']):
                if watch is not None:
                    apply(watch, now)
            state['paused'] = not state['paused']
        return self.mutate(session, action)

    def rest(self, session, *, add=False):
        def action(s):
            state = s['state']
            if state['stage'] != 'rest' or state['paused']:
                raise ValueError('There is no running rest timer.')
            if add:
                state['duration'] += 30
            else:
                self._after_rest(s, self.now())
        return self.mutate(session, action)

    def _after_rest(self, s, at):
        item = self.item(s)
        if s['slot'] == 'morning' and item:
            self._stage(s['state'], 'work', item['seconds'], at)
        else:
            self._stage(s['state'], 'ready')

    def _record_cardio(self, s, at):
        state, item = s['state'], self.item(s)
        self.repo.db.execute('INSERT INTO cardio_logs(day,session_id,item,exercise,seconds) VALUES(?,?,?,?,?)',
                             (s['day'], s['id'], state['item'], item['name'], item['seconds']))
        self._advance(s, 'done', at, finalize=False)
        if self.item(s) is None:
            state['timer_ended'] = at
            self._stage(state, 'confirm_cardio')
        elif item['rest']:
            self._stage(state, 'rest', item['rest'], at)
        else:
            self._after_rest(s, at)

    def tick(self, session):
        state = session['state']
        now = self.now()
        if state['paused'] or not state['countdown'] or timer.elapsed(state['countdown'], now) < state['duration']:
            return session

        def advance(s):
            active = s['state']
            while active['countdown'] and timer.elapsed(active['countdown'], now) >= active['duration']:
                countdown = active['countdown']
                at = countdown['since'] + max(0, active['duration'] - countdown['accumulated'])
                if active['stage'] == 'rest':
                    self._after_rest(s, at)
                elif s['slot'] == 'morning':
                    self._record_cardio(s, at)
                else:
                    self._stage(active, 'confirm')
        return self.mutate(session, advance)

    def complete_set(self, session, values):
        def action(s):
            state, item = s['state'], self.item(s)
            if s['slot'] != 'evening' or state['paused'] or state['stage'] not in ('ready', 'confirm'):
                raise ValueError('Wait for the timer or resume before logging this set.')
            weight = number(values.get('weight'), 'Weight', 0, 1000)
            reps = number(values.get('reps'), 'Seconds per side' if item['seconds'] else 'Repetitions', 1, 3600, integer=True)
            rir = number(values.get('rir'), 'Reps in reserve', 0, 10, integer=True)
            difficulty = number(values.get('difficulty'), 'Difficulty', 1, 5, integer=True)
            at = self.now()
            self.repo.db.execute('INSERT INTO set_logs VALUES(?,?,?,?,?,?,?,?,?,?)',
                                 (s['id'], state['item'], state['set'] + 1, item['name'], weight, reps,
                                  rir, difficulty, int(bool(values.get('form'))), at))
            state['set'] += 1
            if state['set'] == item['sets']:
                self._advance(s, 'done', at)
            if s['status'] == 'active':
                self._stage(state, 'rest', item['rest'], at)
        return self.mutate(session, action)

    def skip(self, session):
        def action(s):
            if s['state']['paused']:
                raise ValueError('Resume before skipping an exercise.')
            self._advance(s, 'skipped', self.now())
            if s['status'] == 'active':
                self._stage(s['state'], 'ready')
        return self.mutate(session, action)

    def _advance(self, s, status, at, *, finalize=True):
        state = s['state']
        self.repo.db.execute('INSERT INTO exercise_logs VALUES(?,?,?,?)',
                             (s['id'], state['item'], self.item(s)['name'], status))
        state['skipped'] += int(status == 'skipped')
        state.update(item=state['item'] + 1, set=0)
        if finalize and self.item(s) is None:
            self._finish(s, at)

    def alternatives(self, session, equipment):
        item = self.item(session)
        if not item or session['state']['set'] or session['state']['stage'] != 'ready':
            return []
        exercise = EXERCISES[item['name']]
        choices = [e for e in EXERCISES.values() if available(e, set(equipment)) and e != exercise]
        if session['slot'] == 'morning':
            if session['plan']['optional'] or session['plan']['recovery']['level'] != 'Green':
                return [n for n in ('Comfortable walking', 'Gentle mobility') if n != exercise.name]
            names = ['Brisk walking', 'Comfortable walking']
            if exercise.name in ('Moderate running', 'Controlled fast running', 'Slow jog or walk'):
                names.append('Easy run/walk')
            if exercise.name in ('Warm-up walking', 'Cool-down walking'):
                names = ['Comfortable walking']
            return [name for name in names if name != exercise.name]
        names = [e.name for e in choices if (e.category == 'core') == (exercise.category == 'core')
                 and (e.primary == exercise.primary or e.motion == exercise.motion or e.name == exercise.alternative)]
        return sorted(names, key=lambda name: (name != exercise.alternative, name))

    def replace(self, session, name, profile):
        def action(s):
            if name not in self.alternatives(s, profile.get('equipment', [])) or s['state']['paused']:
                raise ValueError('Choose an available replacement before logging a set.')
            item = self.item(s)
            if s['slot'] == 'morning':
                item['name'] = name
                return
            saved = s['plan']
            phase = Phase(**saved['phase'])
            history, fresh = self.repo.history(name, date.fromisoformat(s['day']))
            replacement = strength_item(EXERCISES[name], phase, Recovery(**saved['recovery']), profile, history, fresh=fresh)
            replacement['original'] = item['original']
            item.clear()
            item.update(replacement)
        return self.mutate(session, action)

    def finish(self, session):
        return self.mutate(session, self._finish, self.now())

    def interrupt(self, session):
        return self.mutate(session, self._finish, self.now(), interrupted=True)

    def _finish(self, s, at, *, interrupted=False):
        state = s['state']
        walked = state['item'] > state['skipped']
        status = ('partial' if self.item(s) is not None or state['skipped']
                  else 'recovery' if s['plan']['optional'] else 'complete')
        if s['plan']['optional'] and walked:
            status = 'recovery'
        if interrupted:
            status = 'partial'
        self._stage(state, 'finished')
        s.update(status=status, ended=at, elapsed=timer.elapsed(state['overall'], state.get('timer_ended', at)))
        rows = self.repo.rows('''SELECT * FROM set_logs WHERE session_id=? AND weight>0 AND form=1
            ORDER BY weight DESC,reps DESC''', (s['id'],))
        if status in ('complete', 'partial'):
            for row in rows:
                name = row['exercise']
                if 'assisted' in name.lower():
                    continue
                self.repo.db.execute('''INSERT INTO personal_records VALUES(?,?,?,?,?)
                    ON CONFLICT(exercise) DO UPDATE SET session_id=excluded.session_id,day=excluded.day,
                    weight=excluded.weight,reps=excluded.reps WHERE excluded.weight>personal_records.weight
                    OR (excluded.weight=personal_records.weight AND excluded.reps>personal_records.reps)''',
                    (name, s['id'], s['day'], row['weight'], row['reps']))
