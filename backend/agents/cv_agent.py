"""
InterviewX — CV Agent
MediaPipe Face Mesh + emotion recognition from video frames
"""
import cv2
import numpy as np
import mediapipe as mp

mp_face_mesh = mp.solutions.face_mesh
mp_drawing   = mp.solutions.drawing_utils

# Landmark indices for eye contact estimation
LEFT_EYE_INDICES  = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
RIGHT_EYE_INDICES = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
NOSE_TIP_INDEX    = 4
CHIN_INDEX        = 152
LEFT_EAR_INDEX    = 234
RIGHT_EAR_INDEX   = 454


class CVAgent:
    def __init__(self):
        self.face_mesh = mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._frame_results: list[dict] = []

    def process_frame(self, frame_bytes: bytes) -> dict:
        """Process a single JPEG video frame and return facial signals."""
        nparr = np.frombuffer(frame_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w  = frame.shape[:2]

        result = self.face_mesh.process(rgb)

        if not result.multi_face_landmarks:
            return {"face_detected": False}

        landmarks = result.multi_face_landmarks[0].landmark

        # ── Head pose (yaw, pitch, roll) ──────────────────────
        nose_tip    = landmarks[NOSE_TIP_INDEX]
        chin        = landmarks[CHIN_INDEX]
        left_ear    = landmarks[LEFT_EAR_INDEX]
        right_ear   = landmarks[RIGHT_EAR_INDEX]

        yaw   = (nose_tip.x - 0.5) * 180           # left-right
        pitch = (nose_tip.y - chin.y) * 200         # up-down
        roll  = (left_ear.y - right_ear.y) * 180    # tilt

        # ── Eye contact score ─────────────────────────────────
        # Eye contact = face roughly centred + yaw < 15°
        looking_at_camera = abs(yaw) < 15 and abs(pitch) < 20
        eye_contact_score = max(0, 1 - abs(yaw) / 45) * 100

        # ── Blink rate (eye aspect ratio) ────────────────────
        def _eye_aspect_ratio(eye_pts):
            pts = np.array([[landmarks[i].x * w, landmarks[i].y * h] for i in eye_pts])
            # Vertical
            A = np.linalg.norm(pts[1] - pts[5])
            B = np.linalg.norm(pts[2] - pts[4])
            # Horizontal
            C = np.linalg.norm(pts[0] - pts[3])
            return (A + B) / (2.0 * C + 1e-6)

        left_ear_val  = _eye_aspect_ratio(LEFT_EYE_INDICES[:6])
        right_ear_val = _eye_aspect_ratio(RIGHT_EYE_INDICES[:6])
        avg_ear       = (left_ear_val + right_ear_val) / 2
        blink_detected = avg_ear < 0.2

        # ── Mouth openness (engagement proxy) ────────────────
        mouth_top = landmarks[13]
        mouth_bot = landmarks[14]
        mouth_openness = abs(mouth_top.y - mouth_bot.y) * h

        frame_data = {
            "face_detected":      True,
            "yaw_deg":            round(yaw, 2),
            "pitch_deg":          round(pitch, 2),
            "roll_deg":           round(roll, 2),
            "eye_contact_score":  round(eye_contact_score, 2),
            "looking_at_camera":  looking_at_camera,
            "blink_detected":     blink_detected,
            "eye_aspect_ratio":   round(avg_ear, 4),
            "mouth_openness_px":  round(mouth_openness, 2),
        }

        self._frame_results.append(frame_data)
        return frame_data

    def get_session_summary(self) -> dict:
        """Aggregate all frame-level signals into session-level metrics."""
        if not self._frame_results:
            return {"error": "No frames processed"}

        detected = [f for f in self._frame_results if f.get("face_detected")]
        if not detected:
            return {"face_detection_rate": 0.0}

        face_detection_rate = len(detected) / len(self._frame_results)

        avg_eye_contact   = np.mean([f["eye_contact_score"] for f in detected])
        avg_yaw           = np.mean([abs(f["yaw_deg"]) for f in detected])
        avg_pitch         = np.mean([f["pitch_deg"] for f in detected])
        looking_pct       = np.mean([int(f["looking_at_camera"]) for f in detected]) * 100
        blink_rate        = np.mean([int(f["blink_detected"]) for f in detected])

        # Composure index: low head movement = more composed
        yaw_std   = np.std([f["yaw_deg"] for f in detected])
        pitch_std = np.std([f["pitch_deg"] for f in detected])
        composure_index = max(0, 100 - (yaw_std + pitch_std) * 2)

        return {
            "face_detection_rate":    round(face_detection_rate, 3),
            "avg_eye_contact_score":  round(float(avg_eye_contact), 2),
            "looking_at_camera_pct":  round(float(looking_pct), 2),
            "avg_head_yaw_deg":       round(float(avg_yaw), 2),
            "avg_head_pitch_deg":     round(float(avg_pitch), 2),
            "blink_rate_per_frame":   round(float(blink_rate), 4),
            "composure_index":        round(float(composure_index), 2),
            "total_frames_analysed":  len(detected),
        }

    def reset(self):
        self._frame_results = []
