# Sound effects
#
# Each sound is assets/<name>.wav. If a file doesn't exist yet, a simple sound is made in
# code and saved there on startup (like the textures), so you can replace it with your own.
# If the computer has no audio device, the game still runs, just silently.

import math
import os
import random
import struct
import wave

import pygame

import config
import debug
from textures import ASSETS_DIR

RATE = 22050    # samples per second

_sounds = {}
_ambient_channel = None
_enabled = False        # whether sound is currently playing (debug key 8 turns it off)
_available = False      # whether the mixer started at all


# ---- Making the default sounds -------------------------------------------------------
# Each function returns a list of samples between -1 and 1.

def _envelope(i, n, attack, decay_power=1.0):
    # Quick fade in over `attack` samples, then fade out to silence by the end
    if i < attack:
        return i / attack
    return (1 - (i - attack) / max(1, n - attack)) ** decay_power


def _low_pass(samples, amount):
    # Smooths the signal: amount near 0 = very muffled, near 1 = unchanged
    out, last = [], 0.0
    for s in samples:
        last += amount * (s - last)
        out.append(last)
    return out


def _footstep(rng, pitch):
    # A soft, muffled thud: low-passed noise plus a short low tone
    n = int(RATE * 0.13)
    noise = _low_pass([rng.uniform(-1, 1) for _ in range(n)], 0.08)
    out = []
    for i in range(n):
        t = i / RATE
        tone = math.sin(2 * math.pi * 70 * pitch * t) * 0.6
        out.append((noise[i] * 2.5 + tone) * _envelope(i, n, 60, 3))
    return out


def _bump(rng):
    # Like a footstep but lower and heavier
    n = int(RATE * 0.18)
    noise = _low_pass([rng.uniform(-1, 1) for _ in range(n)], 0.05)
    return [(noise[i] * 3 + math.sin(2 * math.pi * 45 * i / RATE)) * _envelope(i, n, 30, 2.5)
            for i in range(n)]


def _door(rng):
    # A metal panel sliding (same length as the door takes to open), ending in a clunk
    slide_n = int(RATE * 0.75)
    noise = _low_pass([rng.uniform(-1, 1) for _ in range(slide_n)], 0.25)
    out = []
    for i in range(slide_n):
        t = i / RATE
        wobble = 1 + 0.01 * math.sin(2 * math.pi * 6 * t)
        ring = sum(math.sin(2 * math.pi * f * wobble * t) for f in (180, 293, 457)) / 3
        fade = min(1.0, i / (RATE * 0.05), (slide_n - i) / (RATE * 0.1))
        out.append((noise[i] * 0.8 + ring * 0.25) * fade * 0.7)
    clunk_n = int(RATE * 0.15)
    clunk_noise = _low_pass([rng.uniform(-1, 1) for _ in range(clunk_n)], 0.1)
    for i in range(clunk_n):
        t = i / RATE
        out.append((clunk_noise[i] * 2 + math.sin(2 * math.pi * 90 * t)) * _envelope(i, clunk_n, 20, 3) * 0.8)
    return out


def _ambient(rng):
    # A low hum that loops seamlessly: every frequency fits a whole number of times in 4 seconds
    n = RATE * 4
    out = []
    for i in range(n):
        t = i / RATE
        swell = 0.75 + 0.25 * math.sin(2 * math.pi * 0.25 * t)     # slowly gets louder and quieter
        hum = (math.sin(2 * math.pi * 55 * t) * 0.6 +
               math.sin(2 * math.pi * 110 * t + 1.0) * 0.3 +
               math.sin(2 * math.pi * 165 * t + 2.0) * 0.1 * (0.5 + 0.5 * math.sin(2 * math.pi * 0.5 * t)))
        out.append(hum * swell * 0.5)
    return out


_GENERATORS = {
    "step_1": lambda rng: _footstep(rng, 1.0),
    "step_2": lambda rng: _footstep(rng, 0.85),   # second step a little lower, so steps alternate
    "bump": _bump,
    "door": _door,
    "ambient": _ambient,
}


def _save_wav(path, samples):
    # Scale so the loudest point is at 90% volume, then save as 16-bit mono
    peak = max(1e-9, max(abs(s) for s in samples))
    data = b"".join(struct.pack("<h", int(s / peak * 0.9 * 32767)) for s in samples)
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(data)


# ---- Playing ---------------------------------------------------------------------------

# Starts the mixer and loads all sounds (making any missing ones). Call after pygame.init().
def init():
    global _available
    try:
        pygame.mixer.init(RATE, -16, 2, 512)    # stereo, so sounds can come from the left or right
    except pygame.error as e:
        print("No sound:", e)
        return
    _available = True

    os.makedirs(ASSETS_DIR, exist_ok=True)
    for name, make in _GENERATORS.items():
        path = os.path.join(ASSETS_DIR, name + ".wav")
        if not os.path.exists(path):
            _save_wav(path, make(random.Random(name)))
        _sounds[name] = pygame.mixer.Sound(path)


# Plays a sound once. pan: -1 = only left speaker, 0 = both, 1 = only right
def play(name, volume=1.0, pan=0.0):
    if not _enabled or name not in _sounds:
        return
    channel = _sounds[name].play()
    if channel:
        v = volume * config.sound_volume
        channel.set_volume(v * min(1.0, 1 - pan), v * min(1.0, 1 + pan))


# Plays a sound coming from position (x, y) in the map: quieter further away,
# and from the left or right depending on where it is compared to where the player looks
def play_at(name, x, y, player, max_dist=10.0):
    dx, dy = x - player.x, y - player.y
    dist = math.hypot(dx, dy)
    if dist >= max_dist:
        return
    volume = 1 - dist / max_dist
    # How far to the right of the view direction it is (y goes down the map)
    right = dx * math.sin(player.angle) + dy * math.cos(player.angle)
    pan = right / dist if dist > 0 else 0.0
    play(name, volume, pan * 0.8)


# Call once per frame: starts/stops everything when sound is toggled with debug key 8
def update():
    global _enabled, _ambient_channel
    want = _available and debug.flags["sound"]
    if want == _enabled:
        return
    _enabled = want
    if want:
        if "ambient" in _sounds:
            _ambient_channel = _sounds["ambient"].play(loops=-1)     # loop forever
            if _ambient_channel:
                _ambient_channel.set_volume(config.ambient_volume)
    else:
        pygame.mixer.stop()
        _ambient_channel = None
