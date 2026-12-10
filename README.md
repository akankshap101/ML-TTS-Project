# Medication Instruction Verification
ECE 4424 team project — Akanksha Potluri's verification contribution.

Whisper Base and a rule-based checker compare medication dose, unit and schedule. This is an experimental screening tool, not a clinical safety system.

## Run
From this folder, using Python 3.12:

```
python evaluate.py
python controlled_error_test.py
```

The first command replays the original paired CSV (78 transcripts); the second checks the 0.25 mg versus 25 mg example at transcript level. Neither requires Whisper. Expected pass counts: eSpeak-NG 21/39; Bark 29/39.

For new audio, install FFmpeg on PATH and run `python -m pip install -r requirements.txt`, then `python transcribe.py audio/espeak espeak --output new_espeak.csv` (or use `audio/neural bark`). Original WAV files and manual listening records are not included. Exact historical ASR settings are not verified.

The checker and paired CSV are preserved from the original project. The batch runner, replay script, transcript regression test and documentation were prepared with ChatGPT assistance for reproducibility. Results measure field agreement, not clinical accuracy. Dataset and audio generation were team contributions.
