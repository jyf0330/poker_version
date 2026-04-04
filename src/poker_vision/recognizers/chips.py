from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageOps

from poker_vision.utils.image import crop_box

try:
    from rapidocr_onnxruntime import RapidOCR
except ImportError:  # pragma: no cover - 可选依赖
    RapidOCR = None


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DIGIT_TEMPLATE_ROOT = PROJECT_ROOT / "assets" / "templates" / "digits"


@dataclass
class DigitMatch:
    digit: str
    score: float
    template_path: str


class DigitTemplateLibrary:
    # 初始化数字模板库，并预加载模板图片。
    def __init__(self, template_dir: Path) -> None:
        self.template_dir = template_dir
        self.templates = self._load_templates(template_dir)

    @staticmethod
    # 从模板目录中读取可用的数字模板图片。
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

    # 将单个数字图像与模板库进行匹配。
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


# 按模板集名称加载并缓存数字模板库。
@lru_cache(maxsize=16)
def load_digit_library(template_set: str) -> DigitTemplateLibrary:
    return DigitTemplateLibrary(DIGIT_TEMPLATE_ROOT / template_set / "white_on_dark")


# 延迟加载 OCR 引擎，避免每次识别都重复初始化。
@lru_cache(maxsize=1)
def load_ocr_engine():
    if RapidOCR is None:
        return None
    use_cuda = False
    use_dml = False
    try:
        import onnxruntime as ort

        if os.environ.get("POKER_VISION_FORCE_CPU", "").strip() != "1":
            providers = set(ort.get_available_providers())
            use_cuda = "CUDAExecutionProvider" in providers
            use_dml = "DmlExecutionProvider" in providers
    except ImportError:
        use_cuda = False
        use_dml = False
    return RapidOCR(
        use_cls=False,
        det_use_cuda=use_cuda,
        cls_use_cuda=use_cuda,
        rec_use_cuda=use_cuda,
        det_use_dml=(not use_cuda and use_dml),
        cls_use_dml=(not use_cuda and use_dml),
        rec_use_dml=(not use_cuda and use_dml),
    )


# 在界面启动后预热 OCR 引擎，减少首次解析等待。
def warmup_ocr_engine() -> None:
    load_ocr_engine()


# 优先用数字模板识别筹码，必要时再回退到 OCR。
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
            "ocr_value": None,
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

    ocr_result = recognize_numeric_region(
        image,
        chips_box,
        search_box=seat_config.get("chips_search"),
        debug_dir=None,
        min_digits=3,
    )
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


# 识别任意数值区域，例如底池、当前下注和座位下注额。
def recognize_numeric_region(
    image: Image.Image,
    box: Dict[str, Any] | None,
    search_box: Dict[str, Any] | None = None,
    debug_dir: Optional[Path] = None,
    min_digits: int = 1,
) -> Dict[str, Any]:
    engine = load_ocr_engine()
    if engine is None or box is None:
        return {"value": None, "raw_text": None, "confidence": None}

    source_box = search_box or box
    crop = crop_box(image, source_box)
    variants = generate_ocr_variants(crop)
    aggregated: Dict[str, Dict[str, Any]] = {}

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)

    for variant_name, variant_image in variants:
        ocr_result = run_ocr_on_image(variant_image, debug_dir, variant_name, engine)
        if not ocr_result:
            continue

        for _, text, confidence in ocr_result:
            normalized = normalize_ocr_number(text)
            if normalized is None or len(normalized) < min_digits:
                continue
            score = float(confidence) + (0.08 * min(len(normalized), 5))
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


# 对普通文本区域做 OCR，适合名称或状态标签。
def recognize_text_region(
    image: Image.Image,
    box: Dict[str, Any] | None,
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    engine = load_ocr_engine()
    if engine is None or box is None:
        return {"text": None, "confidence": None}

    crop = crop_box(image, box)
    candidates = generate_text_variants(crop)
    best_text = None
    best_confidence = 0.0

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)

    for variant_name, variant_image in candidates:
        ocr_result = run_ocr_on_image(variant_image, debug_dir, variant_name, engine)
        if not ocr_result:
            continue
        for _, text, confidence in ocr_result:
            cleaned = clean_ocr_text(text)
            if not cleaned:
                continue
            if float(confidence) >= best_confidence:
                best_text = cleaned
                best_confidence = float(confidence)

    if best_text is None:
        return {"text": None, "confidence": None}
    return {"text": best_text, "confidence": round(best_confidence, 4)}


# 对筹码搜索区域生成多种二值化版本，并聚合 OCR 结果。
def recognize_chips_with_ocr(
    image: Image.Image,
    seat_config: Dict[str, Any],
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    return recognize_numeric_region(
        image,
        seat_config.get("chips"),
        search_box=seat_config.get("chips_search"),
        debug_dir=debug_dir,
        min_digits=3,
    )


# 为同一块截图生成多种适合 OCR 的预处理版本。
def generate_ocr_variants(crop: Image.Image) -> List[tuple[str, Image.Image]]:
    variants: List[tuple[str, Image.Image]] = []
    base = crop.resize((crop.width * 8, crop.height * 8), Image.Resampling.NEAREST)
    variants.append(("base", base))

    gray = ImageOps.autocontrast(ImageOps.grayscale(crop))
    for threshold in (150, 180):
        bw = gray.point(lambda p, t=threshold: 255 if p >= t else 0)
        variants.append(
            (
                f"bw_{threshold}",
                bw.resize((bw.width * 8, bw.height * 8), Image.Resampling.NEAREST),
            )
        )
    return variants


# 为名字和状态这类文本生成较柔和的 OCR 预处理版本。
def generate_text_variants(crop: Image.Image) -> List[tuple[str, Image.Image]]:
    variants: List[tuple[str, Image.Image]] = []
    base = crop.resize((crop.width * 5, crop.height * 5), Image.Resampling.BILINEAR)
    variants.append(("base", base))

    gray = ImageOps.autocontrast(ImageOps.grayscale(crop))
    variants.append(
        (
            "gray",
            gray.resize((gray.width * 5, gray.height * 5), Image.Resampling.BILINEAR),
        )
    )
    for threshold in (170, 210):
        bw = gray.point(lambda p, t=threshold: 255 if p >= t else 0)
        variants.append(
            (
                f"text_bw_{threshold}",
                bw.resize((bw.width * 6, bw.height * 6), Image.Resampling.NEAREST),
            )
        )
    return variants


# 运行一次 OCR，并兼容磁盘输入与内存输入两种模式。
def run_ocr_on_image(
    image: Image.Image,
    debug_dir: Optional[Path],
    variant_name: str,
    engine,
):
    if debug_dir is not None:
        variant_path = debug_dir / f"{variant_name}.png"
        image.save(variant_path)
        result, _ = engine(str(variant_path))
        return result
    result, _ = engine(pil_to_array(image))
    return result


# 对整张桌面截图做一次 OCR，并返回带几何信息的文本块列表。
def recognize_scene_texts(image: Image.Image) -> List[Dict[str, Any]]:
    engine = load_ocr_engine()
    if engine is None:
        return []

    result, _ = engine(pil_to_array(image))
    items: List[Dict[str, Any]] = []
    for box, text, confidence in result or []:
        x_values = [float(point[0]) for point in box]
        y_values = [float(point[1]) for point in box]
        item = {
            "text": clean_ocr_text(text),
            "confidence": float(confidence),
            "box": box,
            "x1": min(x_values),
            "y1": min(y_values),
            "x2": max(x_values),
            "y2": max(y_values),
        }
        item["cx"] = (item["x1"] + item["x2"]) / 2
        item["cy"] = (item["y1"] + item["y2"]) / 2
        items.append(item)
    return items


# 优先直接对原始文件路径做整图 OCR，通常比内存图像更稳。
def recognize_scene_texts_from_path(image_path: Path) -> List[Dict[str, Any]]:
    engine = load_ocr_engine()
    if engine is None:
        return []

    result, _ = engine(str(image_path))
    items: List[Dict[str, Any]] = []
    for box, text, confidence in result or []:
        x_values = [float(point[0]) for point in box]
        y_values = [float(point[1]) for point in box]
        item = {
            "text": clean_ocr_text(text),
            "confidence": float(confidence),
            "box": box,
            "x1": min(x_values),
            "y1": min(y_values),
            "x2": max(x_values),
            "y2": max(y_values),
        }
        item["cx"] = (item["x1"] + item["x2"]) / 2
        item["cy"] = (item["y1"] + item["y2"]) / 2
        items.append(item)
    return items


# 清洗 OCR 文本，把易混字符转换成纯数字串。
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


# 规整普通文本，去掉多余空白和无意义字符。
def clean_ocr_text(text: str) -> Optional[str]:
    if not text:
        return None
    cleaned = re.sub(r"\s+", "", text.strip())
    cleaned = cleaned.strip("[](){}|")
    if not cleaned:
        return None
    return cleaned


# 在原始矩形基础上向四周扩展搜索框。
def expand_box(box: Dict[str, int], dx: int, dy: int, dw: int, dh: int) -> Dict[str, int]:
    return {
        "x": max(0, int(box["x"]) - dx),
        "y": max(0, int(box["y"]) - dy),
        "w": int(box["w"]) + dw,
        "h": int(box["h"]) + dh,
    }


# 把 PIL 图片转换成 OCR 更易接收的 RGB 数组。
def pil_to_array(image: Image.Image):
    import numpy as np

    return np.array(image.convert("RGB"))


# 将筹码图片按列分割成多个候选数字图块。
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


# 统计每一列中高亮像素的数量。
def column_histogram(gray: Image.Image, threshold: int) -> List[int]:
    values: List[int] = []
    for x in range(gray.width):
        count = 0
        for y in range(gray.height):
            if gray.getpixel((x, y)) >= threshold:
                count += 1
        values.append(count)
    return values


# 根据列直方图找出连续的数字候选区域。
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


# 在数字横向范围内检测上下边界。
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


# 裁掉数字图块四周多余的空白区域。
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


# 把数字图像预处理成统一尺寸，便于模板比较。
def preprocess_for_compare(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    gray = ImageOps.autocontrast(ImageOps.grayscale(image))
    return gray.resize(size, Image.Resampling.BILINEAR)


# 计算两个数字图像的模板相似度。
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
