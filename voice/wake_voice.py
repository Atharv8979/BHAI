"""Run: python -m voice.wake_voice
Starts with the built-in 'hey jarvis' word. Replace with hello_bhai.onnx after training."""

import numpy as np
import pyttsx3
import sounddevice as sd
from faster_whisper import WhisperModel
from openwakeword.model import Model
from openwakeword.utils import download_models

from core import agent

RATE = 16000
download_models()
wake = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
stt = WhisperModel("base", compute_type="int8")
history = []


def speak(text):
    engine = pyttsx3.init()
    engine.say(text)
    engine.runAndWait()


def listen():
    while True:
        with sd.InputStream(samplerate=RATE, channels=1, dtype="int16") as mic:
            while True:
                frame = mic.read(1280)[0].flatten()
                if max(wake.predict(frame).values()) > 0.5:
                    break
            print("Listening...")
            audio = mic.read(RATE * 5)[0].flatten().astype(np.float32) / 32768
        # mic is closed here, so BHAI does not hear itself
        text = " ".join(s.text for s in stt.transcribe(audio)[0]).strip()
        if text:
            reply = agent.ask(text, history)
            print(text, "->", reply)
            speak(
                "Please approve this in the app."
                if "WAITING_APPROVAL" in reply
                else reply
            )
        wake.reset()


if __name__ == "__main__":
    listen()
