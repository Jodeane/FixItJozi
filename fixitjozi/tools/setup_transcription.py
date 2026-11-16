"""Download the free multilingual tiny model once; inference then runs locally."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HF_HOME", str(ROOT / ".models/cache"))
from huggingface_hub import snapshot_download

if __name__ == "__main__":
    snapshot_download("Systran/faster-whisper-tiny", local_dir=ROOT / ".models/whisper-tiny",
        cache_dir=ROOT / ".models/cache", allow_patterns=["config.json", "model.bin", "tokenizer.json", "vocabulary.txt", "preprocessor_config.json"])
    print("Local transcription model is ready. Restart Django if it was already running.")
