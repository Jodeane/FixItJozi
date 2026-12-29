"""Transcribe a local synthetic-speech fixture using the actual offline model."""
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','fixitjozi.settings')
import django
django.setup()
from core.transcription import transcribe

if __name__ == '__main__':
    path = Path(sys.argv[1])
    with path.open('rb') as audio:
        result = transcribe(audio,'en')
    print(result)
    words = result['transcript'].lower()
    assert 'clinic' in words and ('hole' in words or 'road' in words), 'Review the synthetic speech transcript.'
