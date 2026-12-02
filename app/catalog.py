"""Offline workout templates and original coaching cues."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Exercise:
    name: str
    category: str
    primary: str
    secondary: str
    equipment: tuple
    sets: int
    low: int
    high: int
    rest: int
    instructions: str
    mistakes: str
    beginner: str
    alternative: str
    motion: str
    unit: str = 'reps'

    @property
    def breathing(self):
        if self.category == 'cardio':
            return 'Breathe rhythmically and slow down if you cannot regain comfortable breathing.'
        if self.unit == 'seconds':
            return 'Keep breathing steadily while you hold the position.'
        return 'Inhale during the easier part of the movement. Exhale through the effort.'

    @property
    def safety(self):
        if self.category == 'cardio':
            return 'Use a clear, stable surface. Slow down or stop if you feel pain or unsteadiness.'
        return 'Use a comfortable range and controlled form. Stop if the movement causes sharp or joint pain.'


EXERCISES = {}


def lift(name, category, primary, secondary, equipment, sets, low, high, motion, instructions,
         mistakes, beginner, alternative, unit='reps'):
    rests = {'compound': 150, 'isolation': 75, 'core': 50}
    EXERCISES[name] = Exercise(name, category, primary, secondary, tuple(equipment.split('|')) if equipment else (),
                               sets, low, high, rests[category], instructions, mistakes, beginner, alternative, motion, unit)


lift('Wall push-up', 'compound', 'Chest', 'Triceps, shoulders', '', 2, 8, 12, 'press', 'Face a wall and place hands at chest height. Bend elbows and push away.', 'Letting the hips sag.', 'Stand closer to the wall.', 'Incline push-up')
lift('Incline push-up', 'compound', 'Chest', 'Triceps, shoulders', '', 3, 8, 12, 'press', 'Place hands on a stable counter. Lower your chest and press up.', 'Flaring elbows or using a sliding surface.', 'Wall push-up', 'Wall push-up')
lift('Prone W raise', 'isolation', 'Upper back', 'Rear shoulders', '', 2, 10, 15, 'pull', 'Lie face down. Bend elbows into a W, lift hands gently and lower.', 'Cranking the neck or arching the lower back.', 'Lift one arm at a time.', 'Standing wall slide')
lift('Standing wall slide', 'isolation', 'Shoulders', 'Upper back', '', 2, 10, 15, 'overhead', 'Stand against a wall. Slide forearms up within a comfortable range.', 'Forcing the shoulders against the wall.', 'Use a shorter range.', 'Prone W raise')
lift('Sit-to-stand', 'compound', 'Quadriceps', 'Glutes, core', '', 2, 8, 12, 'squat', 'Sit on a stable chair. Lean slightly forward and stand through both feet.', 'Dropping onto the seat.', 'Use a higher seat.', 'Bodyweight squat')
lift('Bodyweight squat', 'compound', 'Quadriceps', 'Glutes, core', '', 3, 8, 12, 'squat', 'Bend knees and hips together, then stand through your whole foot.', 'Heels lifting or knees collapsing inward.', 'Sit-to-stand', 'Sit-to-stand')
lift('Bodyweight hip hinge', 'compound', 'Hamstrings', 'Glutes, back', '', 3, 8, 12, 'hinge', 'Softly bend the knees. Push hips back with a neutral back and stand tall.', 'Turning the hinge into a squat.', 'Tap your hips to a wall behind you.', 'Glute bridge')
lift('Supported split squat', 'compound', 'Quadriceps', 'Glutes, core', '', 2, 8, 10, 'lunge', 'Use a stable support. Lower in a split stance, then press through the front foot.', 'Pushing mainly from the rear foot.', 'Use a shallow range.', 'Sit-to-stand', 'reps per leg')
lift('Glute bridge', 'compound', 'Glutes', 'Hamstrings, core', '', 3, 10, 15, 'hinge', 'Lie with knees bent. Drive through heels and raise hips with ribs down.', 'Overarching at the top.', 'Lift through a shorter range.', 'Bodyweight hip hinge')
lift('Bridge heel walkout', 'isolation', 'Hamstrings', 'Glutes', '', 2, 6, 10, 'hinge', 'Hold a low bridge and walk heels out and back in small steps.', 'Dropping hips or rushing.', 'Glute bridge', 'Glute bridge')
lift('Standing bodyweight calf raise', 'isolation', 'Calves', 'Foot stabilizers', '', 3, 12, 20, 'squat', 'Hold a stable support. Rise onto the balls of both feet and lower slowly.', 'Bouncing at the bottom.', 'Use a shorter range.', 'Use a stable support.')
lift('Dead bug', 'core', 'Abdominals', 'Hip stabilizers', '', 2, 8, 12, 'core', 'Lie on your back, brace lightly and lower opposite arm and leg slowly.', 'Arching your lower back.', 'Lower one heel at a time.', 'Reverse crunches')
lift('Side-lying hip adduction', 'isolation', 'Adductors', 'Core', '', 2, 10, 15, 'core', 'Lie on your side with the top foot planted in front. Lift the straight lower leg.', 'Rolling the pelvis backward.', 'Lift through a short range.', 'Supported split squat')
lift('Dumbbell curl', 'isolation', 'Biceps', 'Forearms', 'Dumbbells', 3, 10, 12, 'curl', 'Curl with elbows by your sides, then lower slowly.', 'Swinging the torso.', 'Use a lighter dumbbell.', 'Self-resisted curl')
lift('Self-resisted curl', 'isolation', 'Biceps', 'Forearms', '', 2, 10, 12, 'curl', 'Bend one elbow while applying light resistance with the other hand.', 'Using more resistance than you can control.', 'Use very light resistance.', 'Prone W raise')
lift('Dumbbell lateral raise', 'isolation', 'Side deltoids', 'Upper traps', 'Dumbbells', 3, 12, 15, 'raise', 'Raise arms slightly forward of your sides and stop around shoulder height.', 'Shrugging or swinging.', 'Use lighter weights.', 'Standing wall slide')
lift('Dumbbell row', 'compound', 'Lats', 'Biceps, upper back', 'Dumbbells', 3, 10, 12, 'pull', 'Hinge with a neutral back. Draw elbows toward the hips and lower slowly.', 'Shrugging or rotating your torso.', 'Use a lighter weight.', 'Prone W raise')

lift('Barbell bench press', 'compound', 'Chest', 'Triceps, front deltoids', 'Barbell|Bench', 3, 8, 10, 'press', 'Plant feet and steady shoulder blades. Lower to mid-chest and press smoothly. Use a spotter or properly set safeties.', 'Bouncing off the chest or lifting the hips.', 'Incline push-up', 'Incline push-up')
lift('Incline dumbbell press', 'compound', 'Upper chest', 'Front deltoids, triceps', 'Dumbbells|Bench', 3, 10, 12, 'press', 'Use a low incline. Lower dumbbells to the sides of your chest and press up.', 'Using a steep incline or dropping elbows too low.', 'Incline push-up', 'Incline push-up')
lift('Cable fly', 'isolation', 'Chest', 'Front deltoids', 'Cable', 2, 12, 15, 'raise', 'With soft elbows, sweep hands together at chest height and open slowly.', 'Letting the cable pull the shoulders far behind you.', 'Wall push-up', 'Incline push-up')
lift('Shoulder press', 'compound', 'Deltoids', 'Triceps, upper traps', 'Machines', 3, 10, 10, 'overhead', 'Set the seat so handles start near shoulder height, then press overhead.', 'Arching the back or shrugging hard.', 'Standing wall slide', 'Dumbbell shoulder press')
lift('Lateral raises', 'isolation', 'Side deltoids', 'Upper traps', 'Dumbbells', 3, 15, 15, 'raise', 'Raise slightly forward of your sides and lower with control.', 'Swinging or raising beyond a comfortable height.', 'Standing wall slide', 'Standing wall slide')
lift('Triceps pushdown', 'isolation', 'Triceps', 'Forearms', 'Cable', 3, 12, 12, 'curl', 'Pin elbows to sides and extend them to bring the handle down.', 'Moving elbows forward or leaning on the handle.', 'Wall push-up', 'Incline push-up')
lift('Overhead triceps extension', 'isolation', 'Triceps', 'Shoulder stabilizers', 'Dumbbells', 2, 12, 12, 'overhead', 'Hold a light dumbbell overhead. Bend and straighten elbows within a comfortable range.', 'Flaring the elbows or arching.', 'Wall push-up', 'Incline push-up')
lift('Hanging knee raises', 'core', 'Abdominals', 'Hip flexors, grip', 'Pull-up bar', 3, 12, 12, 'core', 'Hang with controlled shoulders. Bring knees up and curl the pelvis slightly.', 'Swinging the legs.', 'Dead bug', 'Reverse crunches')
lift('Cable crunches', 'core', 'Abdominals', 'Obliques', 'Cable', 3, 15, 15, 'core', 'Kneel with the rope by your temples. Bring ribs toward pelvis slowly.', 'Pulling with the arms or hinging at hips alone.', 'Dead bug', 'Reverse crunches')
lift('Pull-ups or assisted pull-ups', 'compound', 'Lats', 'Biceps, upper back', 'Pull-up bar', 3, 8, 8, 'overhead', 'Pull elbows down to lift your chest toward the bar. Lower slowly. Use assistance as needed.', 'Kipping or craning the neck.', 'Lat pulldown', 'Dumbbell row')
lift('Lat pulldown', 'compound', 'Lats', 'Biceps, upper back', 'Cable', 3, 12, 12, 'overhead', 'Brace with a slight lean. Draw the bar toward the upper chest.', 'Pulling behind your neck or swinging.', 'Use a lighter load.', 'Dumbbell row')
lift('Barbell row', 'compound', 'Upper back', 'Lats, biceps', 'Barbell', 3, 10, 10, 'pull', 'Hinge at the hips. Pull the bar toward lower ribs and lower under control.', 'Jerking the weight or rounding the back.', 'Dumbbell row', 'Dumbbell row')
lift('Seated cable row', 'compound', 'Upper back', 'Lats, biceps', 'Cable', 2, 12, 12, 'pull', 'Sit tall. Pull the handle to lower ribs and reach forward under control.', 'Rocking back and forth.', 'Use a lighter load.', 'Dumbbell row')
lift('Face pulls', 'isolation', 'Rear deltoids', 'Upper back, rotator cuff', 'Cable', 3, 15, 15, 'pull', 'Pull the rope toward your forehead and separate the rope ends.', 'Arching the back or using momentum.', 'Prone W raise', 'Prone W raise')
lift('Barbell curls', 'isolation', 'Biceps', 'Forearms', 'Barbell', 3, 12, 12, 'curl', 'Keep elbows close. Raise and lower the bar without rocking.', 'Swinging or drifting elbows forward.', 'Self-resisted curl', 'Dumbbell curl')
lift('Hammer curls', 'isolation', 'Brachialis', 'Biceps, forearms', 'Dumbbells', 3, 12, 12, 'curl', 'Keep palms facing inward as you curl and lower.', 'Bending wrists or swinging.', 'Self-resisted curl', 'Self-resisted curl')
lift('Barbell squats', 'compound', 'Quadriceps', 'Glutes, trunk', 'Barbell', 4, 8, 10, 'squat', 'Set rack safeties. Brace, sit between hips within a controlled range, then stand.', 'Heels lifting or knees collapsing inward.', 'Sit-to-stand', 'Bodyweight squat')
lift('Leg press', 'compound', 'Quadriceps', 'Glutes, hamstrings', 'Machines', 3, 12, 12, 'squat', 'Keep hips on the pad. Bend knees within that range and press through both feet.', 'Letting the pelvis lift or locking knees hard.', 'Sit-to-stand', 'Bodyweight squat')
lift('Walking lunges', 'compound', 'Quadriceps', 'Glutes, core', 'Dumbbells', 3, 10, 10, 'lunge', 'Step forward, lower with control and push through the front foot to move ahead.', 'Stepping too narrowly or wobbling through reps.', 'Supported split squat', 'Supported split squat', 'reps per leg')
lift('Leg extension', 'isolation', 'Quadriceps', 'Hip stabilizers', 'Machines', 3, 12, 15, 'squat', 'Align knees with the pivot. Straighten the knees slowly then lower.', 'Kicking or forcing end range.', 'Sit-to-stand', 'Sit-to-stand')
lift('Leg curls', 'isolation', 'Hamstrings', 'Calves', 'Machines', 3, 12, 12, 'hinge', 'Align knee with machine pivot. Curl the pad and return slowly.', 'Lifting the hips or speeding through the return.', 'Glute bridge', 'Bridge heel walkout')
lift('Standing calf raises', 'isolation', 'Calves', 'Foot stabilizers', 'Machines', 3, 20, 20, 'squat', 'Rise onto the balls of your feet and lower smoothly.', 'Bouncing or rolling onto the outside of feet.', 'Standing bodyweight calf raise', 'Standing bodyweight calf raise')
lift('Incline barbell press', 'compound', 'Upper chest', 'Triceps, front deltoids', 'Barbell|Bench', 3, 10, 10, 'press', 'Set a low incline and use safeties or a spotter. Lower toward upper chest and press up.', 'Flaring elbows or bouncing.', 'Incline push-up', 'Incline dumbbell press')
lift('Flat dumbbell press', 'compound', 'Chest', 'Triceps, front deltoids', 'Dumbbells|Bench', 3, 12, 12, 'press', 'Plant feet. Lower dumbbells alongside your chest and press up smoothly.', 'Dropping into a deep stretch.', 'Incline push-up', 'Incline push-up')
lift('Pec deck fly', 'isolation', 'Chest', 'Front deltoids', 'Machines', 2, 15, 15, 'raise', 'Adjust seat to chest height and bring the pads or handles together gently.', 'Letting the handles pull you too far back.', 'Wall push-up', 'Incline push-up')
lift('Dumbbell shoulder press', 'compound', 'Deltoids', 'Triceps, upper traps', 'Dumbbells', 3, 10, 10, 'overhead', 'Start at shoulder height. Press overhead with ribs down.', 'Leaning back or clacking weights together.', 'Standing wall slide', 'Standing wall slide')
lift('Cable lateral raises', 'isolation', 'Side deltoids', 'Upper traps', 'Cable', 3, 15, 15, 'raise', 'Raise the handle outward with a soft elbow and lower slowly.', 'Twisting or shrugging into the lift.', 'Standing wall slide', 'Dumbbell lateral raise')
lift('Assisted dips', 'compound', 'Triceps', 'Chest, front deltoids', 'Assisted station', 2, 10, 10, 'press', 'Set enough assistance. Bend elbows within a comfortable range and press back up.', 'Dropping too deeply or letting shoulders roll forward.', 'Incline push-up', 'Incline push-up')
lift('Rope triceps pushdown', 'isolation', 'Triceps', 'Forearms', 'Cable', 3, 12, 12, 'curl', 'Extend elbows with upper arms still, gently separating rope ends at the bottom.', 'Shrugging or moving the torso.', 'Wall push-up', 'Incline push-up')
lift('Bicycle crunches', 'core', 'Obliques', 'Abdominals, hip flexors', '', 3, 20, 20, 'core', 'Rotate ribs toward the opposite bent knee. Alternate slowly.', 'Pulling the head forward or rushing.', 'Dead bug', 'Dead bug')
lift('Side plank', 'core', 'Obliques', 'Glutes, shoulder stabilizers', '', 3, 30, 45, 'plank', 'Stack elbow under shoulder. Lift hips and hold on each side.', 'Letting hips sink or rotating forward.', 'Hold with bottom knee down.', 'Dead bug', 'seconds')
lift('Close-grip lat pulldown', 'compound', 'Lats', 'Biceps, upper back', 'Cable', 3, 12, 12, 'overhead', 'Pull a neutral close-grip handle toward upper chest, keeping shoulders controlled.', 'Swinging or yanking the handle.', 'Use a lighter load.', 'Dumbbell row')
lift('T-bar row', 'compound', 'Upper back', 'Lats, biceps', 'Barbell', 3, 10, 10, 'pull', 'Use a secured landmine or T-bar setup. Row toward ribs with a stable torso.', 'Using a loose bar setup or jerking.', 'Dumbbell row', 'Dumbbell row')
lift('Single-arm dumbbell row', 'compound', 'Lats', 'Biceps, upper back', 'Dumbbells|Bench', 3, 12, 12, 'pull', 'Support one hand on a stable bench. Row the weight toward the hip on each side.', 'Rotating your chest upward.', 'Use a lighter dumbbell.', 'Dumbbell row', 'reps per arm')
lift('Straight-arm pulldown', 'isolation', 'Lats', 'Upper back, triceps', 'Cable', 2, 15, 15, 'pull', 'With soft elbows, draw the handle down from shoulder height to thighs.', 'Bending elbows into a pushdown.', 'Prone W raise', 'Prone W raise')
lift('Reverse pec deck', 'isolation', 'Rear deltoids', 'Upper back', 'Machines', 3, 15, 15, 'raise', 'Face the pad and open arms out to your sides with soft elbows.', 'Shrugging or using momentum.', 'Prone W raise', 'Prone W raise')
lift('Preacher curls', 'isolation', 'Biceps', 'Forearms', 'Machines', 3, 12, 12, 'curl', 'Support upper arms on the pad. Curl and lower without forcing elbow extension.', 'Locking out forcefully or raising shoulders.', 'Self-resisted curl', 'Dumbbell curl')
lift('Incline dumbbell curls', 'isolation', 'Biceps', 'Forearms', 'Dumbbells|Bench', 3, 12, 12, 'curl', 'Rest on an incline bench and curl without moving your upper arms.', 'Swinging through the bottom.', 'Self-resisted curl', 'Dumbbell curl')
lift('Romanian deadlift', 'compound', 'Hamstrings', 'Glutes, trunk', 'Barbell', 3, 10, 10, 'hinge', 'Move hips back with soft knees and a neutral back. Keep the bar close and stand tall.', 'Rounding or chasing depth.', 'Bodyweight hip hinge', 'Bodyweight hip hinge')
lift('Sumo squats', 'compound', 'Quadriceps', 'Adductors, glutes', 'Dumbbells', 3, 12, 12, 'squat', 'Use a comfortable wide stance. Sit down with knees tracking over toes.', 'Forcing an overly wide stance.', 'Sit-to-stand', 'Bodyweight squat')
lift('Bulgarian split squats', 'compound', 'Quadriceps', 'Glutes, core', 'Bench|Dumbbells', 3, 10, 10, 'lunge', 'Place rear foot on a stable low bench. Lower and drive through the front foot.', 'Putting too much pressure on the rear foot.', 'Supported split squat', 'Supported split squat', 'reps per leg')
lift('Seated leg curls', 'isolation', 'Hamstrings', 'Calves', 'Machines', 3, 12, 12, 'hinge', 'Align knees to the pivot and curl heels down. Return slowly.', 'Letting the weight stack yank your legs back.', 'Glute bridge', 'Bridge heel walkout')
lift('Hip thrust', 'compound', 'Glutes', 'Hamstrings, core', 'Barbell|Bench', 3, 12, 12, 'hinge', 'Brace against a stable padded bench. Drive hips up with ribs down.', 'Hyperextending the lower back.', 'Glute bridge', 'Glute bridge')
lift('Hip adductor machine', 'isolation', 'Adductors', 'Hip stabilizers', 'Machines', 2, 15, 15, 'core', 'Use a comfortable start angle and bring pads together under control.', 'Forcing an uncomfortable stretch.', 'Side-lying hip adduction', 'Side-lying hip adduction')
lift('Calf raises', 'isolation', 'Calves', 'Foot stabilizers', 'Machines', 3, 20, 20, 'squat', 'Rise onto the balls of your feet. Pause briefly and lower slowly.', 'Bouncing or leaning sideways.', 'Standing bodyweight calf raise', 'Standing bodyweight calf raise')
lift('Reverse crunches', 'core', 'Abdominals', 'Hip flexors', '', 3, 15, 15, 'core', 'Lie on your back and curl the pelvis up with bent knees.', 'Throwing your legs toward your face.', 'Dead bug', 'Dead bug')
lift('Plank', 'core', 'Abdominals', 'Glutes, shoulders', '', 3, 60, 60, 'plank', 'Set elbows below shoulders. Brace ribs and pelvis and breathe steadily.', 'Letting the low back sag.', 'Plank from knees or a shorter hold.', 'Dead bug', 'seconds')


def cardio(name, equipment, instructions, mistakes, motion='cardio', alternative='Brisk walking'):
    EXERCISES[name] = Exercise(name, 'cardio', 'Cardiorespiratory endurance', 'Legs, trunk', equipment,
                               1, 0, 0, 0, instructions, mistakes, alternative, alternative, motion, 'seconds')


cardio('Warm-up walking', (), 'Begin at a relaxed pace and speed up gradually.', 'Starting at full intensity.')
cardio('Moderate running', (), 'Run at a controlled pace where you can talk in short sentences.', 'Chasing speed when you planned an endurance run.')
cardio('Jumping jacks', (), 'Use soft landings. Step sideways instead of jumping as needed.', 'Landing stiff-legged.', 'raise')
cardio('Skipping', ('Jump rope',), 'Use small hops and turn the rope with the wrists.', 'Jumping too high or swinging the shoulders.', 'raise')
cardio('High knees', (), 'Lift alternating knees with a tall posture. March if impact feels excessive.', 'Leaning back or stomping.')
cardio('Brisk walking', (), 'Walk at a purposeful but sustainable pace.', 'Overstriding or tensing the shoulders.', alternative='Comfortable walking')
cardio('Incline treadmill walking', ('Treadmill',), 'Start at a modest grade. Gradually work toward 5–10% only if comfortable.', 'Holding on to compensate for an incline that is too steep.')
cardio('Cool-down walking', (), 'Ease down to a comfortable walk as breathing settles.', 'Stopping abruptly from a hard effort.')
cardio('Controlled fast running', (), 'Run faster than usual with relaxed form and enough reserve for the next interval.', 'Sprinting at maximum effort.')
cardio('Slow jog or walk', (), 'Use walking or easy jogging until breathing settles.', 'Keeping the recovery pace too hard.')
cardio('Comfortable walking', (), 'Walk at an easy conversational pace.', 'Turning a recovery walk into training.', alternative='Gentle mobility')
cardio('Gentle mobility', (), 'Use slow, comfortable shoulder and hip movements.', 'Forcing end range or painful positions.', 'raise', 'Comfortable walking')
cardio('Easy run/walk', (), 'Alternate short easy jogs with walking. Walk throughout if you cannot talk comfortably.', 'Increasing pace and distance at the same time.')


MORNING = (
    ('Running + cardio', [('Warm-up walking', 300), ('Moderate running', 1500), ('Jumping jacks', 180),
                          ('Skipping', 300), ('High knees', 120), ('Brisk walking', 600), ('Cool-down walking', 300)]),
    ('Incline walking', [('Warm-up walking', 300), ('Incline treadmill walking', 2100), ('Cool-down walking', 300)]),
    ('Brisk walking', [('Warm-up walking', 300), ('Brisk walking', 1800), ('Cool-down walking', 300)]),
    ('Interval running', [('Warm-up walking', 600), *[('Controlled fast running', 30), ('Slow jog or walk', 90)] * 10,
                          ('Cool-down walking', 600)]),
    None,
    None,
    ('Recovery', [('Comfortable walking', 900), ('Gentle mobility', 300)]),
)
MORNING = tuple(MORNING[{4: 0, 5: 2}.get(day, day)] for day in range(7))
EVENING = (
    ('Push A + Abs', ('Barbell bench press', 'Incline dumbbell press', 'Cable fly', 'Shoulder press', 'Lateral raises',
                     'Triceps pushdown', 'Overhead triceps extension', 'Hanging knee raises', 'Cable crunches')),
    ('Pull A', ('Pull-ups or assisted pull-ups', 'Lat pulldown', 'Barbell row', 'Seated cable row', 'Face pulls',
                'Barbell curls', 'Hammer curls')),
    ('Legs A', ('Barbell squats', 'Leg press', 'Walking lunges', 'Leg extension', 'Leg curls', 'Standing calf raises')),
    ('Push B + Abs', ('Incline barbell press', 'Flat dumbbell press', 'Pec deck fly', 'Dumbbell shoulder press',
                     'Cable lateral raises', 'Assisted dips', 'Rope triceps pushdown', 'Bicycle crunches', 'Side plank')),
    ('Pull B', ('Close-grip lat pulldown', 'T-bar row', 'Single-arm dumbbell row', 'Straight-arm pulldown',
                'Reverse pec deck', 'Preacher curls', 'Incline dumbbell curls')),
    ('Legs B + Abs', ('Romanian deadlift', 'Sumo squats', 'Bulgarian split squats', 'Seated leg curls', 'Hip thrust',
                     'Hip adductor machine', 'Calf raises', 'Reverse crunches', 'Plank')),
    ('Complete rest', ()),
)


@dataclass(frozen=True)
class Phase:
    first: int
    last: int
    name: str
    objective: str
    volume: float
    cardio_cap: int
    intervals: int
    reserve: int
    overload: bool = False


PHASES = (
    Phase(1, 7, 'Comeback', 'Rebuild movement capacity', .66, 30, 0, 4),
    Phase(8, 14, 'Adaptation', 'Improve stamina and recovery', .80, 38, 5, 3),
    Phase(15, 21, 'Full Routine', 'Build toward full training volume', 1, 55, 10, 3),
    Phase(22, 28, 'Progressive Overload', 'Build strength at a controlled effort', 1, 55, 10, 2, True),
    Phase(29, 35, 'Deload', 'Reduce accumulated fatigue', .65, 35, 0, 4),
    Phase(36, 42, 'Strength Comeback', 'Resume progressive training when recovered', 1, 50, 8, 3, True),
    Phase(43, 49, 'Peak Training', 'Improve controlled performance', 1, 55, 10, 2, True),
    Phase(50, 56, 'Strong Finish', 'Maintain strength and consistency', 1, 55, 8, 3),
    Phase(57, 60, 'Final Recovery', 'Train lightly and take final measurements', .50, 25, 0, 4),
)
