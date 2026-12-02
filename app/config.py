from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LENGTH = 60
EQUIPMENT = ('Barbell', 'Dumbbells', 'Bench', 'Cable', 'Pull-up bar', 'Machines',
             'Treadmill', 'Jump rope', 'Assisted station')
MEALS = ('Breakfast', 'Lunch', 'Evening snacks', 'Dinner')
MEASUREMENTS = {'weight': 'Weight', 'waist': 'Waist', 'left_thigh': 'Left thigh',
                'right_thigh': 'Right thigh', 'chest': 'Chest', 'hip': 'Hip', 'arm': 'Arm'}
QUOTES = (
    'The comeback starts today.', 'Train with purpose.', 'Stronger than yesterday.',
    'Every completed session counts.', 'Consistency creates transformation.',
    'Recover today. Perform tomorrow.', "Don’t break yourself. Rebuild yourself.",
    'Make room for the next good session.',
)
REMINDERS = {'morning': ('Morning cardio', '07:00'), 'evening': ('Evening gym', '18:00'),
             'water': ('Log water', '13:00'), 'sleep': ('Wind down for sleep', '22:00'),
             'measurement': ('Weekly body measurements', '08:00'),
             'recovery': ('Recovery check-in', '06:45')}
