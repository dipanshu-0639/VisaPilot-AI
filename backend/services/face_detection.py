"""Local OpenCV cascades. No identity recognition or model downloads."""
from pathlib import Path
import math
import cv2


def cascade(name):
    path = Path(cv2.data.haarcascades) / ("haarcascade_" + name + ".xml")
    if not path.is_file():
        raise RuntimeError("Missing OpenCV cascade. See Phase5.md for isolated setup.")
    model = cv2.CascadeClassifier(str(path))
    if model.empty():
        raise RuntimeError("Cannot load cascade " + name)
    return model


def faces(gray):
    boxes = cascade("frontalface_default").detectMultiScale(
        cv2.equalizeHist(gray), scaleFactor=1.08, minNeighbors=6, minSize=(32, 32))
    return [tuple(map(int, box)) for box in boxes]


def eye_tilt(face):
    h, w = face.shape
    detections = cascade("eye").detectMultiScale(
        face[:int(.63*h)], 1.08, 5, minSize=(max(8,w//10), max(8,h//10)))
    centers = sorted((x+a/2, y+b/2) for x,y,a,b in detections)
    pairs = [(x2-x, y2-y) for x,y in centers for x2,y2 in centers
             if x < w/2 < x2 and .22*w < x2-x < .68*w and abs(y2-y) < .22*h]
    if len(pairs) != 1:
        return None
    dx, dy = pairs[0]
    return round(math.degrees(math.atan2(dy, dx)), 1)
