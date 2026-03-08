"""
InterviewX — ASR Agent
Whisper speech-to-text + prosody feature extraction
"""
import io
import re
import numpy as np
import whisper
import librosa
import soundfile as sf

# Load Whisper model once at startup
_model = None

def get_whisper_model():
    global _model
    if _model is None:
        _model = whisper.load_model("medium")
    return _model


FILLER_WORDS = {
    "um", "uh", "like", "you know", "basically", "literally",
    "actually", "so", "right", "okay", "kind of", "sort of"
}


async def transcribe_audio(audio_bytes: bytes, language: str = "en") -> dict:
    """
    Transcribe audio bytes to text using Whisper.
    Returns transcript + speech quality metrics.
    """
    model = get_whisper_model()

    # Write bytes to a buffer
    audio_buf = io.BytesIO(audio_bytes)
    audio_array, sample_rate = sf.read(audio_buf)

    # Ensure mono float32
    if audio_array.ndim > 1:
        audio_array = audio_array.mean(axis=1)
    audio_array = audio_array.astype(np.float32)

    result = model.transcribe(audio_array, language=language, word_timestamps=True)
    transcript = result["text"].strip()

    # Compute speech metrics
    metrics = _compute_speech_metrics(transcript, audio_array, sample_rate, result)
    return {"transcript": transcript, **metrics}


def _compute_speech_metrics(
    transcript: str,
    audio_array: np.ndarray,
    sample_rate: int,
    whisper_result: dict,
) -> dict:
    """Extract speech quality signals from transcript + audio."""
    words = transcript.lower().split()
    word_count = len(words)

    # ── Filler word rate ──────────────────────────────────────
    filler_count = sum(
        1 for w in words
        if w.strip(".,!?") in FILLER_WORDS
    )
    filler_rate = round(filler_count / max(word_count, 1), 3)

    # ── Words per minute ──────────────────────────────────────
    duration_sec = len(audio_array) / sample_rate
    pace_wpm = round((word_count / max(duration_sec, 1)) * 60, 1)

    # ── Vocabulary richness (Type-Token Ratio) ────────────────
    unique_words = set(re.sub(r"[^a-z ]", "", transcript.lower()).split())
    ttr = round(len(unique_words) / max(word_count, 1), 3)

    # ── Prosody via librosa ───────────────────────────────────
    pitches, magnitudes = librosa.piptrack(y=audio_array, sr=sample_rate)
    pitch_values = pitches[magnitudes > np.median(magnitudes)]
    pitch_mean   = float(np.mean(pitch_values)) if len(pitch_values) > 0 else 0.0
    pitch_std    = float(np.std(pitch_values))  if len(pitch_values) > 0 else 0.0

    # ── Energy / RMS ─────────────────────────────────────────
    rms = librosa.feature.rms(y=audio_array)[0]
    energy_mean = float(np.mean(rms))
    energy_std  = float(np.std(rms))

    # ── Sentence completion (does it end with . ? !) ──────────
    sentences = re.split(r"[.!?]", transcript.strip())
    complete_sentences = [s for s in sentences if len(s.strip().split()) > 3]
    completion_rate = round(len(complete_sentences) / max(len(sentences), 1), 3)

    # ── Confidence index (composite 0-100) ───────────────────
    confidence_raw = (
        (1 - filler_rate) * 0.30
        + min(pace_wpm / 160, 1.0) * 0.20
        + min(pitch_std / 50, 1.0) * 0.20
        + min(energy_mean / 0.05, 1.0) * 0.15
        + ttr * 0.15
    )
    confidence_index = round(confidence_raw * 100, 1)

    return {
        "word_count": word_count,
        "duration_sec": round(duration_sec, 2),
        "filler_rate": filler_rate,
        "filler_count": filler_count,
        "pace_wpm": pace_wpm,
        "vocabulary_richness_ttr": ttr,
        "pitch_mean_hz": round(pitch_mean, 2),
        "pitch_variation_std": round(pitch_std, 2),
        "energy_mean": round(energy_mean, 4),
        "sentence_completion_rate": completion_rate,
        "confidence_index": confidence_index,
    }
