import logging
import os
import threading
import time
from collections.abc import Iterator
from math import hypot

logger = logging.getLogger(__name__)


class AnonymousTracker:
    """Short-lived centroid matching for approximate, anonymous within-session counts."""

    def __init__(self, max_distance: float = 80, max_missed_frames: int = 20):
        self.max_distance = max_distance
        self.max_missed_frames = max_missed_frames
        self.tracks: dict[int, tuple[tuple[int, int], int]] = {}
        self.next_id = 1
        self.unique_estimate = 0

    def update(self, boxes: list[tuple[int, int, int, int]]) -> None:
        centers = [((x1 + x2) // 2, (y1 + y2) // 2) for x1, y1, x2, y2 in boxes]
        unmatched = set(self.tracks)
        next_tracks: dict[int, tuple[tuple[int, int], int]] = {}

        for center in centers:
            nearest_id = None
            nearest_distance = self.max_distance
            for track_id in unmatched:
                previous, _missed = self.tracks[track_id]
                distance = hypot(center[0] - previous[0], center[1] - previous[1])
                if distance < nearest_distance:
                    nearest_id, nearest_distance = track_id, distance

            if nearest_id is None:
                nearest_id = self.next_id
                self.next_id += 1
                self.unique_estimate += 1
            else:
                unmatched.remove(nearest_id)
            next_tracks[nearest_id] = (center, 0)

        for track_id in unmatched:
            center, missed = self.tracks[track_id]
            if missed + 1 <= self.max_missed_frames:
                next_tracks[track_id] = (center, missed + 1)

        self.tracks = next_tracks


class DetectionService:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.running = False
        self.frame_id = 0
        self.latest_frame: bytes | None = None
        self.active_count = 0
        self.unique_estimate = 0
        self.peak_count = 0
        self.session_id: str | None = None
        self.source_kind: str | None = None
        self.error: str | None = None

    def start(self, session_id: str, source_kind: str, source: str) -> None:
        with self._lock:
            if self.running:
                raise RuntimeError("A detection session is already running.")
            self.running = True
            self.frame_id = 0
            self.latest_frame = None
            self.active_count = self.unique_estimate = self.peak_count = 0
            self.session_id = session_id
            self.source_kind = source_kind
            self.error = None
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._process, args=(source,), daemon=True, name="churchvision-detection"
            )
            self._thread.start()

    def stop(self) -> dict[str, int | str | None]:
        self._stop.set()
        thread = self._thread
        if thread:
            thread.join(timeout=3)
        with self._lock:
            self.running = bool(thread and thread.is_alive())
            return {
                "running": self.running,
                "session_id": self.session_id,
                "source_kind": self.source_kind,
                "active_people": self.active_count,
                "unique_people_estimate": self.unique_estimate,
                "peak_people_count": self.peak_count,
                "frame_id": self.frame_id,
                "error": self.error,
            }

    def snapshot(self) -> dict[str, int | str | None]:
        with self._lock:
            return {
                "running": self.running,
                "session_id": self.session_id,
                "source_kind": self.source_kind,
                "active_people": self.active_count,
                "unique_people_estimate": self.unique_estimate,
                "peak_people_count": self.peak_count,
                "frame_id": self.frame_id,
                "error": self.error,
            }

    def stream(self) -> Iterator[bytes]:
        last_frame_id = -1
        while True:
            with self._lock:
                frame_id = self.frame_id
                frame = self.latest_frame
                running = self.running
            if frame is not None and frame_id != last_frame_id:
                last_frame_id = frame_id
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
            elif not running:
                return
            else:
                time.sleep(0.05)

    def _process(self, source: str) -> None:
        capture = None
        try:
            import cv2
            from ultralytics import YOLO

            capture = cv2.VideoCapture(source)
            if not capture.isOpened():
                raise RuntimeError("Could not open video source.")

            model = YOLO(os.getenv("YOLO_MODEL", "yolo11n.pt"))
            tracker = AnonymousTracker()
            is_file = os.path.isfile(source)

            while not self._stop.is_set():
                success, frame = capture.read()
                if not success:
                    if is_file:
                        capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    raise RuntimeError("Camera stream ended.")

                result = model.predict(frame, classes=[0], verbose=False)[0]
                boxes: list[tuple[int, int, int, int]] = []
                if result.boxes is not None:
                    for coordinates in result.boxes.xyxy.cpu().tolist():
                        x1, y1, x2, y2 = (int(value) for value in coordinates)
                        boxes.append((x1, y1, x2, y2))
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (36, 200, 125), 2)

                tracker.update(boxes)
                active = len(boxes)
                cv2.putText(
                    frame,
                    f"People now: {active}  |  Anonymous visit estimate: {tracker.unique_estimate}",
                    (16, 32),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (36, 200, 125),
                    2,
                )
                encoded, jpeg = cv2.imencode(".jpg", frame)
                if not encoded:
                    continue
                with self._lock:
                    self.latest_frame = jpeg.tobytes()
                    self.frame_id += 1
                    self.active_count = active
                    self.unique_estimate = tracker.unique_estimate
                    self.peak_count = max(self.peak_count, active)
        except Exception as exc:
            logger.error("Detection worker stopped (%s).", type(exc).__name__)
            with self._lock:
                self.error = "Video processing stopped. Check the backend configuration and logs."
        finally:
            if capture is not None:
                capture.release()
            with self._lock:
                self.running = False


detection_service = DetectionService()
