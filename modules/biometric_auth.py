"""
modules/biometric_auth.py
==========================
Biometric Face-ID module for Library Bot.

Workflow
--------
1. Load all .jpg / .png images from the ``registered_faces/`` folder.
2. Encode each face once and cache it in memory.
3. Open the webcam and continuously compare live frames against the cache.
4. On a confident match, return the matched user name and close the camera.

Dependencies: opencv-python, face_recognition
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Callable, Optional

logger = logging.getLogger("LibraryBot.BiometricAuth")

FACES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "registered_faces")
CONFIDENCE_THRESHOLD = 0.55   # lower = stricter


class FaceAuthenticator:
    """
    Manages face-recognition authentication.

    Usage
    -----
    >>> auth = FaceAuthenticator()
    >>> auth.authenticate(on_success=lambda name: print(f"Welcome {name}"),
    ...                   on_failure=lambda: print("No match found"))
    """

    def __init__(self, faces_dir: str = FACES_DIR) -> None:
        self.faces_dir = faces_dir
        self._known_encodings: list = []
        self._known_names: list[str] = []
        self._loaded = False

    # ------------------------------------------------------------------
    # Encoding cache
    # ------------------------------------------------------------------

    def _load_known_faces(self) -> None:
        """Read registered face images and build encoding cache."""
        try:
            import face_recognition  # type: ignore
        except ImportError:
            logger.error("face_recognition not installed.  Run: pip install face-recognition")
            return

        if not os.path.isdir(self.faces_dir):
            logger.warning("Faces directory not found: %s", self.faces_dir)
            os.makedirs(self.faces_dir, exist_ok=True)
            return

        self._known_encodings.clear()
        self._known_names.clear()

        for fname in os.listdir(self.faces_dir):
            if not fname.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            fpath = os.path.join(self.faces_dir, fname)
            try:
                image = face_recognition.load_image_file(fpath)
                encs = face_recognition.face_encodings(image)
                if encs:
                    self._known_encodings.append(encs[0])
                    name = os.path.splitext(fname)[0]
                    self._known_names.append(name)
                    logger.info("Registered face loaded: %s", name)
                else:
                    logger.warning("No face found in image: %s", fname)
            except Exception as exc:
                logger.error("Error loading face image %s: %s", fname, exc)

        self._loaded = True
        logger.info("Face cache: %d faces loaded.", len(self._known_encodings))

    def reload_faces(self) -> None:
        """Force reload of face encodings (e.g. after new registration)."""
        self._loaded = False
        self._load_known_faces()

    # ------------------------------------------------------------------
    # Authentication entry point
    # ------------------------------------------------------------------

    def authenticate(
        self,
        on_success: Callable[[str], None],
        on_failure: Callable[[], None],
        on_frame: Optional[Callable[[any], None]] = None,
        timeout_seconds: int = 20,
        stop_event: Optional[threading.Event] = None,
    ) -> None:
        """
        Run face-recognition in a blocking loop (call from a worker thread).

        Parameters
        ----------
        on_success   : called with the matched user name string.
        on_failure   : called when the timeout elapses with no match.
        on_frame     : optional callback to receive raw BGR frames (for UI preview).
        timeout_seconds : max seconds to keep camera open.
        stop_event   : external threading.Event to cancel the loop early.
        """
        try:
            import cv2  # type: ignore
            import face_recognition  # type: ignore
        except ImportError as exc:
            logger.error("Missing dependency: %s", exc)
            on_failure()
            return

        if not self._loaded:
            self._load_known_faces()

        if not self._known_encodings:
            logger.warning("No registered faces; authentication cannot proceed.")
            on_failure()
            return

        cap = None
        try:
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                raise RuntimeError("Webcam not accessible.")

            import time
            start = time.time()
            logger.info("Face authentication started (timeout=%ds).", timeout_seconds)

            while True:
                if stop_event and stop_event.is_set():
                    logger.info("Authentication cancelled by stop_event.")
                    on_failure()
                    return

                if time.time() - start > timeout_seconds:
                    logger.warning("Authentication timed out.")
                    on_failure()
                    return

                ret, frame = cap.read()
                if not ret:
                    continue

                if on_frame:
                    on_frame(frame.copy())

                # Downsample for speed
                small = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
                rgb_small = small[:, :, ::-1]  # BGR → RGB

                locations = face_recognition.face_locations(rgb_small)
                encodings = face_recognition.face_encodings(rgb_small, locations)

                for encoding in encodings:
                    distances = face_recognition.face_distance(
                        self._known_encodings, encoding
                    )
                    if len(distances) == 0:
                        continue
                    best_idx = int(distances.argmin())
                    if distances[best_idx] <= CONFIDENCE_THRESHOLD:
                        matched_name = self._known_names[best_idx]
                        logger.info(
                            "Face matched: %s (distance=%.3f)", matched_name, distances[best_idx]
                        )
                        on_success(matched_name)
                        return

        except RuntimeError as exc:
            logger.error("Camera error during auth: %s", exc)
            on_failure()
        except Exception as exc:
            logger.exception("Unexpected error in face authentication: %s", exc)
            on_failure()
        finally:
            if cap and cap.isOpened():
                cap.release()
            logger.info("Face authentication camera released.")

    # ------------------------------------------------------------------
    # Registration helper
    # ------------------------------------------------------------------

    def register_face(self, name: str, save_path: Optional[str] = None) -> Optional[str]:
        """
        Capture a single frame from the webcam and save it as a registered face.

        Returns the saved file path on success, or None on failure.
        """
        try:
            import cv2  # type: ignore
        except ImportError:
            logger.error("opencv-python not installed.")
            return None

        cap = None
        try:
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                raise RuntimeError("Webcam not accessible.")

            os.makedirs(self.faces_dir, exist_ok=True)
            path = save_path or os.path.join(self.faces_dir, f"{name}.jpg")

            # Warm up the camera
            for _ in range(5):
                cap.read()

            ret, frame = cap.read()
            if not ret:
                raise RuntimeError("Could not capture frame.")

            cv2.imwrite(path, frame)
            logger.info("Registered face saved: %s", path)
            self.reload_faces()
            return path

        except Exception as exc:
            logger.error("Face registration error: %s", exc)
            return None
        finally:
            if cap and cap.isOpened():
                cap.release()
