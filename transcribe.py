import argparse
import csv
from pathlib import Path
from practice_checker_with_frequency import check_instruction


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('audio_dir', type=Path)
    parser.add_argument('system', choices=['espeak', 'bark'])
    parser.add_argument('--output', type=Path, default=Path('new_transcriptions.csv'))
    parser.add_argument('--labels', type=Path, default=Path(__file__).parent / 'paired_tts_comparison_updated_checker_20261207.csv')
    args = parser.parse_args()

    import whisper
    model = whisper.load_model('base')
    with args.labels.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['id', 'split', 'system', 'audio_file', 'expected_dose', 'expected_unit', 'frequency', 'transcript', 'decision', 'reason'])
        for row in rows:
            id_num = row['id']
            num = str(int(id_num))
            names = [id_num + '.wav', num + '.wav', num + 'audio.wav', id_num + 'audio.wav']
            found = []
            for name in names:
                path = args.audio_dir / name
                if path.is_file() and path not in found:
                    found.append(path)

            transcript = ''
            audio_file = ''
            if len(found) == 1:
                audio_file = str(found[0])
                result = model.transcribe(audio_file, language='en', fp16=False)
                transcript = result['text'].strip()
                decision, reason = check_instruction(transcript, row['expected_dose'], row['expected_unit'], row['frequency'])
            else:
                decision = 'NOT_RUN'
                reason = 'Missing or ambiguous audio filename.'

            writer.writerow([id_num, row['split'], args.system, audio_file, row['expected_dose'], row['expected_unit'], row['frequency'], transcript, decision, reason])
            print(id_num, decision, reason)


if __name__ == '__main__':
    main()
