"""Wake-word voice loop: 'Hello, BHAI' -> speech to text -> agent -> spoken reply.

Run: python -m voice.wake_voice
Uses hello_bhai.onnx in this folder if you have trained it, otherwise openWakeWord's
built-in hey_jarvis model as a stand-in. Microphone is closed while the reply plays.
"""

from pathlib import Path

import numpy as np
import pyttsx3
import sounddevice as sd
from faster_whisper import WhisperModel
from openwakeword.model import Model
from openwakeword.utils import download_models

from core import agent, state

RATE = 16000
WAKE_FILE = Path(__file__).with_name("hello_bhai.onnx")
history = []

if WAKE_FILE.exists():
    wake = Model(wakeword_models=[str(WAKE_FILE)], inference_framework="onnx")
else:
    download_models()
    wake = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
stt = WhisperModel("base", compute_type="int8")


def tone():
    """Short beep after the wake word so you know it is listening."""
    try:
        beep = 0.15 * np.sin(2 * np.pi * 880 * np.arange(RATE // 4) / RATE)
        sd.play(beep, samplerate=RATE, blocking=True)
    except Exception:
        pass


def speak(text):
    if state.machine.state == "WAITING_APPROVAL":
        state.machine.set("IDLE", "waiting for approval")
    else:
        state.machine.set("SPEAKING", "voice reply")
    engine = pyttsx3.init()
    engine.say(text)
    engine.runAndWait()
    state.machine.set("IDLE", "voice done")


def listen():
    while True:
        state.machine.set("IDLE", "waiting for wake word")
        with sd.InputStream(samplerate=RATE, channels=1, dtype="int16") as mic:
            while True:
                frame = mic.read(1280)[0].flatten()
                if max(wake.predict(frame).values()) > 0.5:
                    break
            state.machine.set("LISTENING", "wake word")
            tone()
            audio = mic.read(RATE * 5)[0].flatten().astype(np.float32) / 32768
        # stream closed here, so BHAI does not hear itself speak
        text = " ".join(s.text for s in stt.transcribe(audio)[0]).strip()
        if text:
            reply = agent.ask(text, history)
            print(text, "->", reply)
            speak("Please approve this in the app." if "WAITING_APPROVAL" in reply else reply)
        else:
            state.machine.set("IDLE", "nothing heard")
        wake.reset()


if __name__ == "__main__":
    listen()
