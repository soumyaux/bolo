"""Audio handling on made-up clips, so no recordings are needed."""

import numpy as np

from bolo import audio
from bolo.stt.base import flac_seconds

RATE = 16000


def tone(seconds: float, level: int) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return (np.sin(2 * np.pi * 220 * t) * level).astype(np.int16)


def quiet(seconds: float) -> np.ndarray:
    return np.random.default_rng(1).integers(-5, 6, int(seconds * RATE)).astype(np.int16)


def test_silence_has_nothing_to_send():
    assert len(audio.prepare(quiet(2))) == 0


def test_a_click_is_not_speech():
    clip = np.concatenate([quiet(1), tone(0.04, 12000), quiet(1)])
    assert len(audio.prepare(clip)) == 0


def test_silence_around_speech_is_cut_with_a_small_margin():
    clip = np.concatenate([quiet(2), tone(1, 8000), quiet(2)])
    kept = audio.seconds(audio.prepare(clip))
    assert 1.0 <= kept <= 1.6


def test_quiet_speech_is_raised_but_never_clips():
    clip = np.concatenate([quiet(1), tone(1, 4000), quiet(1)])
    peak = np.abs(audio.prepare(clip).astype(np.int32)).max()
    assert 28000 <= peak <= 29000


def test_flac_keeps_the_length():
    assert abs(flac_seconds(audio.to_flac(tone(1.5, 8000))) - 1.5) < 0.01


# ---------- pause_at / quietest (#7) ----------

def test_pause_at_finds_the_middle_of_a_pause():
    # Pause exactly 0.3 s, the default minimum: the cut lands in its middle.
    clip = np.concatenate([tone(1, 12000), quiet(0.3), tone(1, 12000)])
    at = audio.pause_at(clip, RATE, after=0)
    assert at is not None and 1.1 * RATE <= at <= 1.2 * RATE


def test_pause_at_after_a_pause_has_already_passed():
    clip = np.concatenate([tone(1, 12000), quiet(1), tone(1, 12000)])
    assert audio.pause_at(clip, RATE, after=int(2.2 * RATE)) is None


def test_pause_at_just_before_the_pause_still_finds_it():
    clip = np.concatenate([tone(1, 12000), quiet(0.3), tone(1, 12000)])
    at = audio.pause_at(clip, RATE, after=int(0.9 * RATE))
    assert at is not None and 1.1 * RATE <= at <= 1.2 * RATE


def test_pause_at_returns_none_when_less_than_the_minimum_remains():
    # after=1.1 s leaves only 0.2 s of the 0.3 s pause ahead of it.
    clip = np.concatenate([tone(1, 12000), quiet(0.3), tone(1, 12000)])
    assert audio.pause_at(clip, RATE, after=int(1.1 * RATE)) is None


def test_pause_at_returns_none_without_a_long_enough_pause():
    # Five 0.1 s gaps in loud speech: quiet is 17% of the clip, so the noise
    # floor is real, but no gap reaches the 0.3 s minimum.
    clip = np.concatenate([np.concatenate([tone(0.5, 12000), quiet(0.1)]) for _ in range(5)])
    assert audio.pause_at(clip, RATE, after=0) is None


def test_pause_at_ignores_a_pause_shorter_than_the_minimum():
    clip = np.concatenate([np.concatenate([tone(0.5, 12000), quiet(0.1)]) for _ in range(5)])
    assert audio.pause_at(clip, RATE, after=0) is None  # 0.1 s < default 0.3 s
    at = audio.pause_at(clip, RATE, after=0, pause=0.05)
    assert at is not None and 2.9 * RATE <= at <= 3.0 * RATE  # in the last gap


def test_quietest_picks_the_quiet_stretch():
    clip = np.concatenate([tone(1, 12000), quiet(1), tone(1, 4000)])
    at = audio.quietest(clip, RATE, after=0)
    assert 1.0 * RATE <= at < 2.0 * RATE


def test_quietest_ignores_what_is_before_after():
    clip = np.concatenate([quiet(1), tone(2, 12000)])
    assert audio.quietest(clip, RATE, after=RATE) == RATE  # first window of the tone


def test_quietest_after_the_end_returns_the_end():
    clip = tone(2, 12000)
    assert audio.quietest(clip, RATE, after=len(clip) + 1000) == len(clip)


def test_quietest_clamps_a_negative_after():
    clip = np.concatenate([tone(1, 12000), quiet(1), tone(1, 12000)])
    at = audio.quietest(clip, RATE, after=-500)
    assert 1.0 * RATE <= at < 2.0 * RATE  # inside the pause, as if after were 0
