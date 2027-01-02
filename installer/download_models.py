"""First-run hardware check and Ollama model downloader."""

import subprocess
import sys

from core.onboarding import detect_model_tier


def pull(model):
    print("pulling", model)
    return subprocess.call(["ollama", "pull", model])


def main():
    choice = detect_model_tier()
    print("detected:", choice)
    model = choice["model"]
    if pull(model) != 0:
        print("could not pull", model, "- falling back to qwen3.5:4b")
        model = "qwen3.5:4b"
        pull(model)
    pull("nomic-embed-text")
    print("models ready. set CHAT_MODEL in config.py to", model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
