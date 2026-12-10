import csv
from pathlib import Path
from practice_checker_with_frequency import check_instruction

path = Path(__file__).parent / 'paired_tts_comparison_updated_checker_20261207.csv'
with path.open(encoding='utf-8-sig', newline='') as f:
    rows = list(csv.DictReader(f))

matches = 0
total = 0
for system in ['espeak', 'bark']:
    counts = {'development': [0, 0], 'test': [0, 0], 'overall': [0, 0]}
    for row in rows:
        transcript = row[system + '_transcript']
        decision, reason = check_instruction(transcript, row['expected_dose'], row['expected_unit'], row['frequency'])
        for split in [row['split'], 'overall']:
            counts[split][1] += 1
            if decision == 'PASS':
                counts[split][0] += 1
        total += 1
        if decision == row[system + '_decision']:
            matches += 1
        else:
            print('Decision mismatch:', system, row['id'])
    for split in counts:
        passed, n = counts[split]
        print(f'{system:7} {split:12} {passed}/{n} ({passed/n:.1%})')

print(f'Recorded decisions reproduced: {matches}/{total}')
assert matches == total
