"""Run as a CLI or import validate_photo(path, country)."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np

if __package__:
    from . import face_detection as detector
else:
    import face_detection as detector

RULES = Path(__file__).resolve().parents[2] / "data" / "photo_rules"
COUNTRIES = ("japan", "singapore", "thailand", "uae")


def validate_photo(path, country):
    country = country.strip().lower()
    if country not in COUNTRIES:
        raise ValueError("Choose Japan, Singapore, Thailand or UAE.")
    rule = json.loads((RULES / (country + ".json")).read_text(encoding="utf-8"))
    path = Path(path)
    if not path.is_file() or not 0 < path.stat().st_size <= 20 * 1024**2:
        raise ValueError("Check the photo path and file size (prototype limit 20 MiB).")
    image = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Unreadable photo. Try a JPEG or PNG.")
    return assess(image, rule)


def assess(image, rule):
    h, w = image.shape[:2]
    hints = {}
    metrics = {"pixels": [w, h]}
    if min(w,h) < 300:
        hints["resolution"] = "Use a sharper original with more pixels."
    if rule.get("pixels") and [w,h] != rule["pixels"]:
        hints["dimensions"] = "Check the upload size against the selected portal."
    if rule.get("print_mm"):
        a,b = rule["print_mm"]
        if abs((w/h)/(a/b)-1) > .04:
            hints["aspect"] = "Check the intended print crop and application channel."
    scale = min(1, 960/max(w,h))
    if scale < 1:
        image = cv2.resize(image, (max(1,round(w*scale)),max(1,round(h*scale))),
                           interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    H,W = gray.shape
    side = max(1, W//10)
    top = max(1, H//4)
    corners = np.concatenate([image[:top,:side], image[:top,-side:]], axis=1)
    white = float(np.mean(corners.min(axis=2) >= 220))
    metrics["white_corner_fraction"] = round(white,3)
    if white < .90:
        hints["background"] = "Check for shadows or colour against a plain white background."
    boxes = detector.faces(gray) if min(W,H) >= 32 else []
    metrics["faces_detected"] = len(boxes)
    if len(boxes) != 1:
        hints["face_count"] = "Use a clear, front-facing portrait of one person."
    else:
        x,y,bw,bh = boxes[0]
        face = gray[y:y+bh,x:x+bw]
        tilt = detector.eye_tilt(face)
        sharp = float(cv2.Laplacian(cv2.resize(face,(200,200)),cv2.CV_64F).var())
        mean = float(face.mean())
        metrics.update(face_box_height_fraction=round(bh/H,3), tilt_degrees=tilt,
                       sharpness=round(sharp,1), mean_face_brightness=round(mean,1))
        if abs((x+bw/2)/W-.5) > .09 or not .30 <= (y+bh/2)/H <= .60:
            hints["position"] = "Centre the face and leave space above the head."
        if not .38 <= bh/H <= .79:
            hints["framing"] = "Check the full head and chin against the official template."
        if tilt is None:
            hints["eyes"] = "Eye locations uncertain. Check eye visibility and tilt manually."
        elif abs(tilt) > 5:
            hints["tilt"] = "Keep both eyes level when retaking the photo."
        if sharp < 45:
            hints["blur"] = "Check focus at full size and retake if blurred."
        if mean < 50 or mean > 215:
            hints["exposure"] = "Check exposure and lighting manually."
    return dict(status="check_flags" if hints else "manual_review", requires_manual_review=True,
                metrics=metrics, suggestions=hints, guidance=rule,
                limitations="Estimates only. Check full background, actual head size, age of photo and portal rules.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination")
    cli.add_argument("--image", required=True)
    args = cli.parse_args()
    try:
        print(json.dumps(validate_photo(args.image,args.destination), indent=2))
    except (ValueError, OSError, RuntimeError, cv2.error) as error:
        cli.error(str(error))
