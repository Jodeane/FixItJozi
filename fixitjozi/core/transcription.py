"""Bounded, local CPU transcription. No uploads or transcripts are logged."""
from functools import lru_cache
from django.conf import settings


class TranscriptionUnavailable(Exception):
    pass


@lru_cache(maxsize=1)
def model():
    if not (settings.TRANSCRIPTION_MODEL_PATH / "model.bin").is_file():
        raise TranscriptionUnavailable("Local transcription is not configured. You can still type a transcript.")
    try:
        from faster_whisper import WhisperModel
        return WhisperModel(str(settings.TRANSCRIPTION_MODEL_PATH), device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True)
    except (ImportError, RuntimeError, OSError, ValueError) as exc:
        raise TranscriptionUnavailable("Local transcription is temporarily unavailable. You can still type a transcript.") from exc


def transcribe(audio, language=""):
    engine = model()
    import av
    import numpy as np
    # Decode at most two minutes, instead of allocating an unbounded compressed clip.
    audio.seek(0)
    chunks, count = [], 0
    try:
        with av.open(audio) as container:
            if not container.streams.audio:
                raise ValueError("This recording contains no audio.")
            if container.duration and container.duration > 121 * av.time_base:
                raise ValueError("Keep recordings under two minutes.")
            resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
            for frame in container.decode(audio=0):
                for converted in resampler.resample(frame):
                    values = converted.to_ndarray().reshape(-1)
                    count += values.size
                    if count > 121 * 16000:
                        raise ValueError("Keep recordings under two minutes.")
                    chunks.append(values)
            for converted in resampler.resample(None):
                chunks.append(converted.to_ndarray().reshape(-1))
        if not chunks or count < 1600:
            raise ValueError("Record at least a short sentence before transcribing.")
    except av.error.FFmpegError as exc:
        raise ValueError("The recording could not be read. Record it again.") from exc
    samples = np.concatenate(chunks).astype(np.float32) / 32768.0
    # Only force languages this model explicitly supports; otherwise auto-detect.
    supported = {"en", "af", "xh", "zu", "st", "tn", "ss", "ve", "ts", "nso", "nr"}
    available = set(engine.supported_languages)
    selected = language if language in supported & available else None
    segments, info = engine.transcribe(samples, language=selected, beam_size=1, vad_filter=True, condition_on_previous_text=False)
    text = " ".join(segment.text.strip() for segment in segments).strip()[:5000]
    return {"transcript": text, "language": info.language, "duration": round(len(samples)/16000, 1), "engine": "local-whisper"}
