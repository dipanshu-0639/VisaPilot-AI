
import os
import re
from pathlib import Path

os.environ["FLAGS_use_mkldnn"] = "0"

import cv2
from paddleocr import PaddleOCR


# Initialize PaddleOCR
ocr = PaddleOCR(
    lang="en",
    device="cpu",
    enable_mkldnn=False,
    use_doc_orientation_classify=True,
    use_doc_unwarping=True,
    use_textline_orientation=True,
    text_det_limit_side_len=1920
)


# Improve image quality
def preprocess_image(image):

    if image is None:
        raise ValueError("Unable to read image")

    height, width = image.shape[:2]

    if max(width, height) < 1600:

        scale = 1600 / max(width, height)

        image = cv2.resize(
            image,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_CUBIC
        )

    # Contrast enhancement
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)

    l, a, b = cv2.split(lab)

    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    )

    l = clahe.apply(l)

    enhanced = cv2.merge((l, a, b))

    image = cv2.cvtColor(
        enhanced,
        cv2.COLOR_LAB2BGR
    )

    # Image sharpening
    blurred = cv2.GaussianBlur(
        image, (0, 0), 2
    )

    image = cv2.addWeighted(
        image, 1.4, blurred, -0.4, 0
    )

    return image


# Common OCR function
def run_ocr(image, region=False):

    options = {}

    # Cropped text regions do not need
    # document orientation or unwarping
    if region:
        options = {
            "use_doc_orientation_classify": False,
            "use_doc_unwarping": False,
            "use_textline_orientation": False
        }

    results = ocr.predict(
        input=image,
        **options
    )

    extracted_text = []

    for result in results:

        data = result.json["res"]

        texts = data.get("rec_texts", [])
        scores = data.get("rec_scores", [])

        for text, score in zip(texts, scores):

            extracted_text.append({
                "text": text,
                "confidence": round(float(score), 4)
            })

    return extracted_text


# General passport OCR
def extract_passport_text(image_path):

    image = cv2.imread(str(image_path))

    image = preprocess_image(image)

    return run_ocr(image)


# Crop a region using relative coordinates
def crop_region(image, x1, y1, x2, y2):

    height, width = image.shape[:2]

    return image[
        int(height * y1):int(height * y2),
        int(width * x1):int(width * x2)
    ].copy()


# Prepare cropped regions for OCR
def prepare_region(region):

    if region.size == 0:
        raise ValueError("Empty image region")

    height, width = region.shape[:2]

    scale = max(2.0, 1600 / width)

    region = cv2.resize(
        region,
        None,
        fx=scale,
        fy=scale,
        interpolation=cv2.INTER_CUBIC
    )

    # Add padding to prevent OCR from
    # missing characters near image edges
    region = cv2.copyMakeBorder(
        region,
        40,
        40,
        40,
        40,
        cv2.BORDER_CONSTANT,
        value=(255, 255, 255)
    )

    return region


# Dedicated MRZ extraction
def extract_mrz_region(image_path):

    image = cv2.imread(str(image_path))

    if image is None:
        raise ValueError("Unable to read passport")

    # ROI for current two-page passport layout
    mrz_region = crop_region(
        image,
        0.0,
        0.41,
        1.0,
        0.52
    )

    mrz_region = prepare_region(mrz_region)

    results = run_ocr(
        mrz_region,
        region=True
    )

    return results


# Dedicated file number extraction
def extract_file_number(image_path):

    image = cv2.imread(str(image_path))

    if image is None:
        raise ValueError("Unable to read passport")

    # Bottom-left region of the second page
    file_region = crop_region(
        image,
        0.0,
        0.94,
        0.75,
        1.0
    )

    file_region = prepare_region(file_region)

    results = run_ocr(
        file_region,
        region=True
    )

    candidates = []

    for item in results:

        text = item["text"].upper()

        text = re.sub(r"\s+", "", text)

        # Expected Indian passport file number format
        if re.fullmatch(r"[A-Z]{2}[0-9]{13}", text):

            candidates.append({
                "text": text,
                "confidence": item["confidence"]
            })

    if candidates:

        best = max(
            candidates,
            key=lambda item: item["confidence"]
        )

        return best["text"]

    return None


# Test all OCR modules
if __name__ == "__main__":

    project_root = Path(__file__).resolve().parents[2]

    image_path = (
        project_root
        / "data"
        / "raw"
        / "sample_passport.jpg"
    )

    if not image_path.exists():

        print("Passport image not found!")

    else:

        print("\nGENERAL PASSPORT OCR")
        print("-" * 60)

        results = extract_passport_text(image_path)

        for item in results:

            print(
                f"{item['text']} | "
                f"Confidence: "
                f"{item['confidence'] * 100:.2f}%"
            )

        print("\nDEDICATED MRZ EXTRACTION")
        print("-" * 60)

        mrz_results = extract_mrz_region(image_path)

        for item in mrz_results:

            print(
                f"{item['text']} | "
                f"Confidence: "
                f"{item['confidence'] * 100:.2f}%"
            )

        print("\nFILE NUMBER EXTRACTION")
        print("-" * 60)

        file_number = extract_file_number(image_path)

        print(f"File Number: {file_number}")

        print("\nOCR processing completed!")
