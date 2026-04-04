from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from PIL import Image, ImageOps

from poker_vision.utils.image import crop_box

try:
    from rapidocr_onnxruntime import RapidOCR
except ImportError:  # pragma: no cover - optional dependency
    RapidOCR = None


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DIGIT_TEMPLATE_ROOT = PROJECT_ROOT / "assets" / "templates" / "digits"


@dataclass
class DigitMatch:
    digit: str
    score: float
    template_path: str


class DigitTemplateLibrary:
    def __init__(self, template_dir: Path) -> None:
        self.template_dir = template_dir
        self.templates = self._load_templates(template_dir)

    @staticmethod
    def _load_templates(template_dir: Path) -> List[tuple[str, Path, Image.Image]]:
        if not template_dir.exists():
            return []
        templates: List[tuple[str, Path, Image.Image]] = []
        for path in sorted(template_dir.glob("*.png")):
            stem = path.stem
            digit = stem.split("_", 1)[0]
            if not digit or not digit[0].isdigit():
                continue
            templates.append((digit[0], path, Image.open(path)))
        return templates

    def match(self, glyph_image: Image.Image) -> Optional[DigitMatch]:
        if not self.templates:
            return None
        best_digit = ""
        best_score = -1.0
        best_path = ""
        for digit, path, template in self.templates:
            score = similarity_score(glyph_image, template)
            if score > best_score:
                best_digit = digit
                best_score = score
                best_path = str(path)
        if best_score < 0.68:
            return None
        return DigitMatch(digit=best_digit, score=round(best_score, 4), template_path=best_path)


@lru_cache(maxsize=16)
def load_digit_library(template_set: str) -> DigitTemplateLibrary:
    return DigitTemplateLibrary(DIGIT_TEMPLATE_ROOT / template_set / "white_on_dark")


@lru_cache(maxsize=1)
def load_ocr_engine():
    if RapidOCR is None:
        return None
    return RapidOCR()


def recognize_chips(
    image: Image.Image,
    seat_config: Dict[str, Any],
    template_set: str,
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    chips_box = seat_config.get("chips")
    if not chips_box:
        return {
            "value": None,
            "digits": [],
            "matches": [],
            "template_count": 0,
            "ocr_text": None,
            "ocr_confidence": None,
        }

    crop = crop_box(image, chips_box)
    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)
        crop.save(debug_dir / "chips_crop.png")

    digit_images = split_digits(crop)
    library = load_digit_library(template_set)

    digits: List[str] = []
    matches: List[Dict[str, Any]] = []
    for index, digit_image in enumerate(digit_images):
        if debug_dir is not None:
            digit_image.save(debug_dir / f"digit_{index}.png")
        match = library.match(digit_image)
        if match is None:
            matches.append({"index": index, "digit": None, "score": None, "template_path": None})
            continue
        digits.append(match.digit)
        matches.append(
            {
                "index": index,
                "digit": match.digit,
                "score": match.score,
                "template_path": match.template_path,
            }
        )

    high_confidence = all((match["score"] or 0) >= 0.78 for match in matches if match["digit"] is not None)
    value = None
    if digits and len(digits) == len(digit_images) and len(digits) >= 2 and high_confidence:
        value = int("".join(digits))

    ocr_result = recognize_chips_with_ocr(image, seat_config, debug_dir)
    if value is None and ocr_result["value"] is not None:
        value = ocr_result["value"]
        if not digits:
            digits = list(str(value))

    return {
        "value": value,
        "digits": digits,
        "matches": matches,
        "template_count": len(library.templates),
        "ocr_text": ocr_result["raw_text"],
        "ocr_confidence": ocr_result["confidence"],
        "ocr_value": ocr_result["value"],
    }


def recognize_chips_with_ocr(
    image: Image.Image,
    seat_config: Dict[str, Any],
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    engine = load_ocr_engine()
    if engine is None:
        return {"value": None, "raw_text": None, "confidence": None}

    chips_box = seat_config.get("chips")
    search_box = seat_config.get("chips_search")
    if not search_box:
        return {"value": None, "raw_text": None, "confidence": None}
    crop = crop_box(image, search_box)

    candidates = generate_ocr_variants(crop)
    aggregated: Dict[str, Dict[str, Any]] = {}

    if debug_dir is not None:
        (debug_dir / "ocr_variants").mkdir(parents=True, exist_ok=True)

    for variant_name, variant_image in candidates:
        variant_path = None
        if debug_dir is not None:
            variant_path = debug_dir / "ocr_variants" / f"{variant_name}.png"
            variant_image.save(variant_path)
            result, _ = engine(str(variant_path))
        else:
            result, _ = engine(pil_to_array(variant_image))
        if not result:
            continue

        for _, text, confidence in result:
            normalized = normalize_ocr_number(text)
            if normalized is None:
                continue
            if len(normalized) < 3:
                continue
            score = float(confidence) + (0.08 * min(len(normalized), 4))
            bucket = aggregated.setdefault(
                normalized,
                {"score_sum": 0.0, "best_confidence": 0.0, "best_text": text},
            )
            bucket["score_sum"] += score
            if float(confidence) > bucket["best_confidence"]:
                bucket["best_confidence"] = float(confidence)
                bucket["best_text"] = text

    if not aggregated:
        return {"value": None, "raw_text": None, "confidence": None}

    normalized, payload = max(
        aggregated.items(),
        key=lambda item: (item[1]["score_sum"], item[1]["best_confidence"], len(item[0])),
    )
    return {
        "value": int(normalized),
        "raw_text": payload["best_text"],
        "confidence": round(payload["best_confidence"], 4),
    }


def generate_ocr_variants(crop: Image.Image) -> List[tuple[str, Image.Image]]:
    variants: List[tuple[str, Image.Image]] = []
    base = crop.resize((crop.width * 12, crop.height * 12), Image.Resampling.NEAREST)
    variants.append(("base", base))

    gray = ImageOps.autocontrast(ImageOps.grayscale(crop))
    for threshold in (120, 130, 140, 150, 160, 170):
        bw = gray.point(lambda p, t=threshold: 255 if p >= t else 0)
        variants.append(
            (
                f"bw_{threshold}",
                bw.resize((bw.width * 12, bw.height * 12), Image.Resampling.NEAREST),
            )
        )
    return variants


def normalize_ocr_number(text: str) -> Optional[str]:
    if not text:
        return None
    translated = (
        text.upper()
        .replace("O", "0")
        .replace("Q", "0")
        .replace("I", "1")
        .replace("L", "4")
        .replace("S", "5")
        .replace("B", "8")
        .replace("Z", "2")
    )
    translated = translated.replace(".", "").replace(",", "").replace("-", "").replace("_", "")
    digits = re.sub(r"[^0-9]", "", translated)
    if len(digits) < 2:
        return None
    return digits


def expand_box(box: Dict[str, int], dx: int, dy: int, dw: int, dh: int) -> Dict[str, int]:
    return {
        "x": max(0, int(box["x"]) - dx),
        "y": max(0, int(box["y"]) - dy),
        "w": int(box["w"]) + dw,
        "h": int(box["h"]) + dh,
    }


def pil_to_array(image: Image.Image):
    import numpy as np

    return np.array(image.convert("RGB"))


def split_digits(image: Image.Image) -> List[Image.Image]:
    scaled = image.resize((image.width * 12, image.height * 12), Image.Resampling.NEAREST)
    gray = ImageOps.autocontrast(ImageOps.grayscale(scaled))
    threshold = 150
    histogram = column_histogram(gray, threshold)
    segments = find_histogram_segments(histogram, min_value=10, min_width=10)

    digit_images: List[Image.Image] = []
    for start, end in segments:
        top, bottom = detect_y_bounds(gray, start, end, threshold)
        if bottom - top < 12:
            continue
        digit = scaled.crop((start, top, end, bottom))
        digit = trim_white_foreground(digit, threshold)
        if digit.width < 8 or digit.height < 8:
            continue
        digit_images.append(digit)
    return digit_images


def column_histogram(gray: Image.Image, threshold: int) -> List[int]:
    values: List[int] = []
    for x in range(gray.width):
        count = 0
        for y in range(gray.height):
            if gray.getpixel((x, y)) >= threshold:
                count += 1
        values.append(count)
    return values


def find_histogram_segments(values: List[int], min_value: int, min_width: int) -> List[tuple[int, int]]:
    segments: List[tuple[int, int]] = []
    in_run = False
    start = 0
    for index, value in enumerate(values):
        active = value >= min_value
        if active and not in_run:
            in_run = True
            start = index
        elif not active and in_run:
            if index - start >= min_width:
                segments.append((start, index))
            in_run = False
    if in_run and len(values) - start >= min_width:
        segments.append((start, len(values)))
    return segments


def detect_y_bounds(gray: Image.Image, start: int, end: int, threshold: int) -> tuple[int, int]:
    rows: List[int] = []
    for y in range(gray.height):
        count = 0
        for x in range(start, end):
            if gray.getpixel((x, y)) >= threshold:
                count += 1
        if count >= max(2, int((end - start) * 0.10)):
            rows.append(y)
    if not rows:
        return 0, gray.height
    return max(0, min(rows) - 2), min(gray.height, max(rows) + 3)


def trim_white_foreground(image: Image.Image, threshold: int) -> Image.Image:
    gray = ImageOps.grayscale(image)
    xs: List[int] = []
    ys: List[int] = []
    for y in range(gray.height):
        for x in range(gray.width):
            if gray.getpixel((x, y)) >= threshold:
                xs.append(x)
                ys.append(y)
    if not xs or not ys:
        return image
    left = max(0, min(xs) - 1)
    right = min(gray.width, max(xs) + 2)
    top = max(0, min(ys) - 1)
    bottom = min(gray.height, max(ys) + 2)
    return image.crop((left, top, right, bottom))


def preprocess_for_compare(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    gray = ImageOps.autocontrast(ImageOps.grayscale(image))
    return gray.resize(size, Image.Resampling.BILINEAR)


def similarity_score(left: Image.Image, right: Image.Image) -> float:
    prepared_left = preprocess_for_compare(left, right.size)
    prepared_right = preprocess_for_compare(right, right.size)
    diff_total = 0
    pixel_count = right.size[0] * right.size[1]
    for y in range(right.size[1]):
        for x in range(right.size[0]):
            diff_total += abs(prepared_left.getpixel((x, y)) - prepared_right.getpixel((x, y)))
    normalized_diff = diff_total / (255 * pixel_count)
    return max(0.0, 1.0 - normalized_diff)
