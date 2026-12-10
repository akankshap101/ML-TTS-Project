from practice_checker_with_frequency import check_instruction

correct = 'Take 0.25 milligrams once daily.'
incorrect = 'Take 25 milligrams once daily.'

for text in [correct, incorrect]:
    decision, reason = check_instruction(text, 0.25, 'mg', 'once_daily')
    print(text, decision, reason)
    if text == correct:
        assert decision == 'PASS'
    else:
        assert decision == 'FLAG'

print('Injected dosage factor:', 25 / 0.25)
