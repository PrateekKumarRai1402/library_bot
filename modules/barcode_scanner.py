"""
modules/barcode_scanner.py
===========================
Vision Barcode Module for Library Bot.

Uses OpenCV to open a webcam frame loop and pyzbar to decode
ISBN-13 / EAN barcodes.  Once a barcode is successfully decoded,
the camera loop closes and the ISBN string is returned.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Optional

logger = logging.getLogger("LibraryBot.BarcodeScanner")

# How long (seconds) to keep the scanner open before giving up
SCAN_TIMEOUT: int = 30


class BarcodeScanner:
    """
    Webcam-based barcode scanner.

    Usage
    -----
    >>> scanner = BarcodeScanner()
    >>> isbn = scanner.scan_blocking(timeout=20)  # blocks until found or timeout
    """

    def __init__(self) -> None:
        self._check_deps()

    @staticmethod
    def _check_deps() -> None:
        missing = []
        try:
            import cv2  # noqa: F401
        except ImportError:
            missing.append("opencv-python")
        try:
            from pyzbar import pyzbar  # noqa: F401
        except ImportError:
            missing.append("pyzbar")
        if missing:
            logger.warning(
                "Missing barcode scanner dependencies: %s. "
                "Install with: pip install %s",
                ", ".join(missing),
                " ".join(missing),
            )

    # ------------------------------------------------------------------
    # Blocking scan (call from a worker thread)
    # ------------------------------------------------------------------

    def scan_blocking(
        self,
        timeout: int = SCAN_TIMEOUT,
        on_frame: Optional[Callable] = None,
        stop_event: Optional[threading.Event] = None,
    ) -> Optional[str]:
        """
        Open the webcam and block until an ISBN/EAN barcode is scanned
        or the *timeout* elapses.

        Parameters
        ----------
        timeout     : max seconds to keep the camera open.
        on_frame    : optional callback(frame_bgr) for UI preview.
        stop_event  : threading.Event to cancel scan early.

        Returns
        -------
        Decoded ISBN string, or None if not found.
        """
        try:
            import cv2  # type: ignore
            from pyzbar import pyzbar  # type: ignore
        except ImportError as exc:
            logger.error("Barcode scanner dependencies missing: %s", exc)
            return None

        cap = None
        try:
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                raise RuntimeError("Webcam not accessible for barcode scan.")

            logger.info("Barcode scanner started (timeout=%ds).", timeout)
            start = time.time()

            while True:
                if stop_event and stop_event.is_set():
                    logger.info("Barcode scan cancelled.")
                    return None

                if time.time() - start > timeout:
                    logger.warning("Barcode scan timed out.")
                    return None

                ret, frame = cap.read()
                if not ret:
                    continue

                if on_frame:
                    # Draw scanning overlay before callback
                    overlay = self._draw_overlay(frame.copy())
                    on_frame(overlay)

                # Attempt to decode barcodes in the current frame
                barcodes = pyzbar.decode(frame)
                for barcode in barcodes:
                    raw_data = barcode.data.decode("utf-8", errors="ignore").strip()
                    btype = barcode.type  # e.g. 'EAN13', 'CODE128'

                    if not raw_data:
                        continue

                    # Normalise: remove any hyphens (ISBN-13 sometimes has them)
                    isbn = raw_data.replace("-", "").replace(" ", "")
                    logger.info("Barcode decoded: %s (type=%s)", isbn, btype)
                    return isbn

        except RuntimeError as exc:
            logger.error("Camera error: %s", exc)
            return None
        except Exception as exc:
            logger.exception("Unexpected error in barcode scanner: %s", exc)
            return None
        finally:
            if cap and cap.isOpened():
                cap.release()
            logger.info("Barcode scanner camera released.")

    # ------------------------------------------------------------------
    # Async scan (fires callback in a daemon thread)
    # ------------------------------------------------------------------

    def scan_async(
        self,
        on_result: Callable[[Optional[str]], None],
        on_frame: Optional[Callable] = None,
        stop_event: Optional[threading.Event] = None,
        timeout: int = SCAN_TIMEOUT,
    ) -> threading.Thread:
        """
        Run the barcode scan in a background daemon thread.

        Parameters
        ----------
        on_result   : callback(isbn_or_None) called when scan completes.
        on_frame    : optional callback(frame_bgr) for preview.
        stop_event  : threading.Event to cancel.
        timeout     : max seconds.

        Returns
        -------
        The started Thread object.
        """
        def _worker() -> None:
            result = self.scan_blocking(
                timeout=timeout, on_frame=on_frame, stop_event=stop_event
            )
            on_result(result)

        t = threading.Thread(target=_worker, daemon=True, name="BarcodeScanner")
        t.start()
        return t

    # ------------------------------------------------------------------
    # Visual overlay helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _draw_overlay(frame) -> any:  # type: ignore
        """Draw a targeting rectangle and instructional text onto *frame*."""
        try:
            import cv2  # type: ignore
            h, w = frame.shape[:2]
            # Draw a centre rectangle
            cx, cy = w // 2, h // 2
            rw, rh = w // 3, h // 4
            cv2.rectangle(
                frame,
                (cx - rw, cy - rh),
                (cx + rw, cy + rh),
                (0, 255, 80),
                2,
            )
            cv2.putText(
                frame,
                "Align barcode within box",
                (cx - rw, cy - rh - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 80),
                2,
            )
        except Exception:
            pass
        return frame

    # ------------------------------------------------------------------
    # Damage / condition quality check (mock implementation)
    # ------------------------------------------------------------------

    @staticmethod
    def assess_book_condition(frame=None) -> str:
        """
        Mock visual quality-check for returned book condition.

        In a real deployment this would run an image-quality model
        (blur detection, scratch detection, cover-damage detection).
        Here we simulate three possible outcomes via a deterministic
        heuristic on frame brightness.

        Returns one of: 'Good' | 'Fair' | 'Damaged'
        """
        try:
            import cv2  # type: ignore
            import numpy as np  # type: ignore

            if frame is None:
                # Capture a quick frame for assessment
                cap = cv2.VideoCapture(0)
                ret, frame = cap.read()
                cap.release()
                if not ret:
                    return "Unknown"

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            mean_brightness = float(np.mean(gray))
            blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())

            logger.info(
                "Book QC — brightness=%.1f, blur=%.1f", mean_brightness, blur_score
            )

            # Heuristic thresholds (illustrative)
            if blur_score < 50:
                condition = "Damaged"   # Very blurry → possible heavy damage
            elif mean_brightness < 60:
                condition = "Fair"      # Very dark image → possibly stained
            else:
                condition = "Good"

            logger.info("Book condition assessed: %s", condition)
            return condition

        except Exception as exc:
            logger.error("Book condition assessment error: %s", exc)
            return "Unknown"
