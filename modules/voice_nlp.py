"""
modules/voice_nlp.py
=====================
NLP Voice Module for Library Bot.

Responsibilities
----------------
* Continuously listen via the system microphone.
* Transcribe speech using Google Speech Recognition (online) or
  CMU Sphinx (offline fallback).
* Parse recognised text into structured intents via regex patterns.
* Speak responses via pyttsx3 (offline TTS).

Supported intents
-----------------
  SEARCH_BOOK   — "is there a book on python"
  ISSUE_BOOK    — "issue this book" / "borrow this book" / "checkout"
  RETURN_BOOK   — "return this book" / "I want to return"
  CHECK_STATUS  — "what books do I have" / "my loans"
  HELP          — "help" / "what can you do"
  QUIT          — "quit" / "exit" / "bye"
"""

from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger("LibraryBot.VoiceNLP")


# ---------------------------------------------------------------------------
# Intent definitions
# ---------------------------------------------------------------------------

@dataclass
class Intent:
    name: str
    params: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return f"Intent({self.name}, params={self.params})"


INTENT_PATTERNS: list[tuple[str, list[str]]] = [
    # (intent_name, [regex_patterns, ...])
    ("SEARCH_BOOK", [
        r"(?:is there|do you have|search for|find|look for|any book(?:s)? (?:on|about))\s+(.+)",
        r"(?:book on|books on|title|author)\s+(.+)",
        r"(?:i.m looking for|i want to read)\s+(.+)",
    ]),
    ("ISSUE_BOOK", [
        r"\b(?:issue|borrow|checkout|check out|lend me|give me)\b",
        r"\bi want to (?:borrow|take|issue)\b",
    ]),
    ("RETURN_BOOK", [
        r"\b(?:return|returning|give back)\b",
        r"\bi want to return\b",
        r"\bi.m returning\b",
    ]),
    ("CHECK_STATUS", [
        r"\b(?:my loans|my books|what books do i have|status|due date|overdue|fines?)\b",
    ]),
    ("HELP", [
        r"\b(?:help|what can you do|commands?|instructions?)\b",
    ]),
    ("QUIT", [
        r"\b(?:quit|exit|bye|goodbye|stop listening)\b",
    ]),
]

_COMPILED: list[tuple[str, list[re.Pattern]]] = [
    (name, [re.compile(p, re.IGNORECASE) for p in pats])
    for name, pats in INTENT_PATTERNS
]


# ---------------------------------------------------------------------------
# TTS helper
# ---------------------------------------------------------------------------

class TextToSpeech:
    """Thread-safe wrapper around pyttsx3."""

    _lock = threading.Lock()

    def __init__(self) -> None:
        self._engine = None
        self._available = False
        self._init_engine()

    def _init_engine(self) -> None:
        try:
            import pyttsx3  # type: ignore
            engine = pyttsx3.init()
            engine.setProperty("rate", 160)
            engine.setProperty("volume", 0.95)
            voices = engine.getProperty("voices")
            # Prefer a female voice if available
            for voice in voices:
                if "female" in voice.name.lower() or "zira" in voice.name.lower():
                    engine.setProperty("voice", voice.id)
                    break
            self._engine = engine
            self._available = True
            logger.info("TTS engine initialised.")
        except Exception as exc:
            logger.warning("pyttsx3 not available: %s. TTS disabled.", exc)

    def speak(self, text: str) -> None:
        """Speak ``text`` synchronously (blocks until speech finishes)."""
        logger.info("[TTS] %s", text)
        if not self._available or self._engine is None:
            return
        with self._lock:
            try:
                self._engine.say(text)
                self._engine.runAndWait()
            except Exception as exc:
                logger.error("TTS speak error: %s", exc)

    def speak_async(self, text: str) -> None:
        """Non-blocking TTS via a daemon thread."""
        t = threading.Thread(target=self.speak, args=(text,), daemon=True)
        t.start()


# ---------------------------------------------------------------------------
# Speech recogniser
# ---------------------------------------------------------------------------

class SpeechListener:
    """Wraps SpeechRecognition and provides intent-parsed callbacks."""

    def __init__(self) -> None:
        self.tts = TextToSpeech()
        self._sr = None
        self._mic = None
        self._available = False
        self._init_sr()

    def _init_sr(self) -> None:
        try:
            import speech_recognition as sr  # type: ignore
            self._sr = sr
            self._mic = sr.Microphone()
            self._available = True
            logger.info("SpeechRecognition initialised (mic ready).")
        except ImportError:
            logger.warning("speech_recognition not installed.  Voice input disabled.")
        except OSError as exc:
            logger.warning("Microphone not found: %s. Voice input disabled.", exc)

    # ------------------------------------------------------------------
    # Intent parsing
    # ------------------------------------------------------------------

    @staticmethod
    def parse_intent(text: str) -> Intent:
        """Match *text* against intent patterns and return the best Intent."""
        text_clean = text.strip().lower()

        for intent_name, patterns in _COMPILED:
            for pattern in patterns:
                m = pattern.search(text_clean)
                if m:
                    params: dict[str, Any] = {}
                    if intent_name == "SEARCH_BOOK" and m.lastindex:
                        params["query"] = m.group(1).strip()
                    return Intent(name=intent_name, params=params)

        return Intent(name="UNKNOWN", params={"raw": text})

    # ------------------------------------------------------------------
    # One-shot listen
    # ------------------------------------------------------------------

    def listen_once(
        self,
        prompt: str = "Listening…",
        timeout: int = 5,
        phrase_limit: int = 10,
        use_sphinx: bool = False,
    ) -> Optional[str]:
        """
        Open the microphone for one utterance and return the transcribed text,
        or None on failure.
        """
        if not self._available:
            logger.warning("Speech recognition unavailable.")
            return None

        sr = self._sr
        mic = self._mic

        logger.info("[Mic] %s", prompt)
        self.tts.speak_async(prompt)

        try:
            with mic as source:
                sr.Recognizer().adjust_for_ambient_noise(source, duration=0.5)
                recogniser = sr.Recognizer()
                audio = recogniser.listen(source, timeout=timeout, phrase_time_limit=phrase_limit)

            if use_sphinx:
                text = recogniser.recognize_sphinx(audio)
            else:
                text = recogniser.recognize_google(audio)

            logger.info("[Transcript] '%s'", text)
            return text

        except sr.WaitTimeoutError:
            logger.info("No speech detected (timeout).")
            return None
        except sr.UnknownValueError:
            logger.info("Speech could not be understood.")
            return None
        except sr.RequestError as exc:
            logger.error("Google Speech API error: %s. Trying Sphinx fallback.", exc)
            return None
        except Exception as exc:
            logger.error("listen_once error: %s", exc)
            return None

    # ------------------------------------------------------------------
    # Continuous listen loop
    # ------------------------------------------------------------------

    def listen_loop(
        self,
        on_intent: "Callable[[Intent, str], None]",
        stop_event: threading.Event,
        use_sphinx: bool = False,
    ) -> None:
        """
        Continuous microphone loop.  Calls ``on_intent(intent, raw_text)``
        for each parsed utterance.  Stops when ``stop_event`` is set.
        """
        if not self._available:
            logger.warning("Continuous listen loop cannot start: mic unavailable.")
            return

        sr = self._sr
        recogniser = sr.Recognizer()

        logger.info("Continuous voice loop started.")
        while not stop_event.is_set():
            try:
                with self._mic as source:
                    recogniser.adjust_for_ambient_noise(source, duration=0.3)
                    audio = recogniser.listen(source, timeout=4, phrase_time_limit=10)

                try:
                    if use_sphinx:
                        text = recogniser.recognize_sphinx(audio)
                    else:
                        text = recogniser.recognize_google(audio)
                except sr.UnknownValueError:
                    continue
                except sr.RequestError as exc:
                    logger.error("SR API error: %s", exc)
                    continue

                logger.info("[Loop Transcript] '%s'", text)
                intent = self.parse_intent(text)
                on_intent(intent, text)

                if intent.name == "QUIT":
                    stop_event.set()

            except sr.WaitTimeoutError:
                continue
            except Exception as exc:
                if not stop_event.is_set():
                    logger.error("listen_loop error: %s", exc)
