from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageOps

from poker_vision.recognizers.chips import (
    clean_ocr_text,
    generate_text_variants,
    load_ocr_engine,
    pil_to_array,
    run_ocr_on_image,
)
from poker_vision.utils.image import crop_box


PROJECT_ROOT = Path(__file__).resolve().parents[3]
CARD_TEMPLATE_ROOT = PROJECT_ROOT / "assets" / "templates" / "cards"
SUIT_TEMPLATE_ROOT = PROJECT_ROOT / "assets" / "templates" / "suits"


@dataclass
class CardMatch:
    code: str
    score: float
    template_path: str


@dataclass
class SuitMatch:
    suit: str
    score: float
    template_path: str


class CardTemplateLibrary:
    # 初始化牌面模板库，并预加载模板图片。
    def __init__(self, template_dir: Path) -> None:
        self.template_dir = template_dir
        self.templates = self._load_templates(template_dir)

    @property
    # 返回当前模板库中是否存在可用模板。
    def available(self) -> bool:
        return bool(self.templates)

    # 将一张牌图片与模板库逐个比对，返回最佳匹配结果。
    def match(self, card_image: Image.Image) -> Optional[CardMatch]:
        if not self.templates:
            return None

        best_code = ""
        best_score = -1.0
        best_path = ""

        for code, template_path, template_image in self.templates:
            score = similarity_score(card_image, template_image)
            if score > best_score:
                best_code = code
                best_score = score
                best_path = str(template_path)

        if best_score < 0.70:
            return None

        return CardMatch(code=best_code, score=round(best_score, 4), template_path=best_path)

    @staticmethod
    # 从模板目录加载所有牌面 PNG 文件。
    def _load_templates(template_dir: Path) -> List[tuple[str, Path, Image.Image]]:
        if not template_dir.exists():
            return []

        templates: List[tuple[str, Path, Image.Image]] = []
        for path in sorted(template_dir.glob("*.png")):
            code = path.stem.upper()
            image = Image.open(path)
            templates.append((code, path, image))
        return templates


class SuitTemplateLibrary:
    # 初始化花色模板库，通常只包含四个花色图标。
    def __init__(self, template_dir: Path) -> None:
        self.template_dir = template_dir
        self.templates = self._load_templates(template_dir)

    @staticmethod
    # 从目录中加载花色模板图片。
    def _load_templates(template_dir: Path) -> List[tuple[str, Path, Image.Image]]:
        if not template_dir.exists():
            return []
        templates: List[tuple[str, Path, Image.Image]] = []
        for path in sorted(template_dir.glob("*.png")):
            suit = path.stem.upper()
            if suit not in {"S", "H", "D", "C"}:
                continue
            templates.append((suit, path, Image.open(path)))
        return templates

    # 对花色图标做模板匹配。
    def match(self, suit_image: Image.Image) -> Optional[SuitMatch]:
        if not self.templates:
            return None

        best_suit = ""
        best_score = -1.0
        best_path = ""
        for suit, template_path, template_image in self.templates:
            score = similarity_score(suit_image, template_image)
            if score > best_score:
                best_suit = suit
                best_score = score
                best_path = str(template_path)

        if best_score < 0.62:
            return None
        return SuitMatch(suit=best_suit, score=round(best_score, 4), template_path=best_path)


# 按模板集名称加载并缓存牌面模板库。
@lru_cache(maxsize=16)
def load_card_library(template_set: str) -> CardTemplateLibrary:
    template_dir = CARD_TEMPLATE_ROOT / template_set / "full"
    return CardTemplateLibrary(template_dir)


# 按模板集名称加载并缓存花色模板库。
@lru_cache(maxsize=16)
def load_suit_library(template_set: str) -> SuitTemplateLibrary:
    template_dir = SUIT_TEMPLATE_ROOT / template_set
    return SuitTemplateLibrary(template_dir)


# 识别 hero 手牌区域中的所有卡牌。
def recognize_hero_cards(
    image: Image.Image,
    layout: Dict[str, Any],
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    regions = layout.get("regions", {})
    boxes = regions.get("hero_cards") or []
    if boxes:
        if layout.get("card_recognizer") == "mobile_ocr_suit":
            fast_result = recognize_mobile_cards_from_group_ocr(
                image=image,
                layout=layout,
                boxes=boxes,
                group_box=merge_boxes(boxes),
                debug_dir=debug_dir,
                prefix="hero_card",
            )
            if fast_result["cards"]:
                return fast_result
        card_images = [crop_box(image, box) for box in boxes]
        return recognize_cards_from_images(
            card_images=card_images,
            layout=layout,
            debug_dir=debug_dir,
            prefix="hero_card",
        )

    group_box = regions.get("hero_cards_group")
    if not group_box:
        return {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}

    group_image = crop_box(image, group_box)
    return recognize_cards_from_group_image(
        group_image=group_image,
        layout=layout,
        debug_dir=debug_dir,
        prefix="hero_card",
    )


# 识别公共牌区域中的所有卡牌。
def recognize_board_cards(
    image: Image.Image,
    layout: Dict[str, Any],
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    regions = layout.get("regions", {})
    boxes = regions.get("board_cards") or []
    if boxes:
        if layout.get("card_recognizer") == "mobile_ocr_suit" and regions.get("board_cards_group"):
            fast_result = recognize_mobile_board_cards_from_group(
                image=image,
                layout=layout,
                debug_dir=debug_dir,
            )
            if fast_result["cards"]:
                return fast_result
        card_images = [crop_box(image, box) for box in boxes]
        return recognize_cards_from_images(
            card_images=card_images,
            layout=layout,
            debug_dir=debug_dir,
            prefix="board_card",
        )

    group_box = regions.get("board_cards_group")
    if not group_box:
        return {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}

    group_image = crop_box(image, group_box)
    return recognize_cards_from_group_image(
        group_image=group_image,
        layout=layout,
        debug_dir=debug_dir,
        prefix="board_card",
    )


# 对移动端公共牌区域做一次 OCR，再按牌位分配牌点，避免逐张重复 OCR。
def recognize_mobile_board_cards_from_group(
    image: Image.Image,
    layout: Dict[str, Any],
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    regions = layout.get("regions", {})
    group_box = regions.get("board_cards_group")
    boxes = regions.get("board_cards") or []
    if not group_box or not boxes:
        return {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}

    group_image = crop_box(image, group_box)
    group_items = recognize_rank_items_from_group(group_image)
    if not group_items:
        return {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}

    return recognize_mobile_cards_from_group_ocr(
        image=image,
        layout=layout,
        boxes=boxes,
        group_box=group_box,
        debug_dir=debug_dir,
        prefix="board_card",
    )


# 对一组移动端卡牌区域做一次整块 OCR，再按卡位分配牌点和花色。
def recognize_mobile_cards_from_group_ocr(
    image: Image.Image,
    layout: Dict[str, Any],
    boxes: List[Dict[str, Any]],
    group_box: Dict[str, Any],
    debug_dir: Optional[Path],
    prefix: str,
) -> Dict[str, Any]:
    group_image = crop_box(image, group_box)
    group_items = recognize_rank_items_from_group(group_image)
    if not group_items:
        return {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}

    template_set = layout.get("template_set") or layout.get("layout_name", "default_8max")
    suit_library = load_suit_library(template_set)
    matches: List[Dict[str, Any]] = []
    recognized_cards: List[str] = []

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)
        group_image.save(debug_dir / f"{prefix}_group.png")

    for index, box in enumerate(boxes):
        card_image = crop_box(image, box)
        if debug_dir is not None:
            card_image.save(debug_dir / f"{prefix}_{index}.png")

        relative_x = box["x"] - group_box["x"]
        relative_y = box["y"] - group_box["y"]
        rank_item = find_rank_item_for_card(group_items, relative_x, relative_y, box["w"], box["h"])
        suit_crop = extract_suit_crop(card_image)
        suit_by_color = classify_suit_by_color(suit_crop)
        suit_match = suit_library.match(suit_crop)
        suit = suit_by_color or (suit_match.suit if suit_match is not None else None)
        rank = rank_item["rank"] if rank_item is not None else None
        code = f"{rank}{suit}" if rank and suit else None

        matches.append(
            {
                "index": index,
                "code": code,
                "score": rank_item["confidence"] if rank_item is not None else None,
                "template_path": suit_match.template_path if suit_match is not None else None,
                "rank_text": rank_item["raw_text"] if rank_item is not None else None,
                "rank_confidence": rank_item["confidence"] if rank_item is not None else None,
                "suit": suit,
                "suit_score": suit_match.score if suit_match is not None else None,
                "suit_method": "color" if suit_by_color else "template",
            }
        )
        if code:
            recognized_cards.append(code)

    return {
        "cards": recognized_cards,
        "matches": matches,
        "template_set": template_set,
        "template_count": 0,
    }


# 从成组牌图中切出单牌并完成识别。
def recognize_cards_from_group_image(
    group_image: Image.Image,
    layout: Dict[str, Any],
    debug_dir: Optional[Path] = None,
    prefix: str = "card",
) -> Dict[str, Any]:
    cards = split_cards_from_group(group_image)
    return recognize_cards_from_images(cards, layout, debug_dir=debug_dir, prefix=prefix)


# 对一组单牌图片执行识别。
def recognize_cards_from_images(
    card_images: List[Image.Image],
    layout: Dict[str, Any],
    debug_dir: Optional[Path] = None,
    prefix: str = "card",
) -> Dict[str, Any]:
    card_recognizer = layout.get("card_recognizer", "template")
    template_set = layout.get("template_set") or layout.get("layout_name", "default_8max")
    library = load_card_library(template_set)
    suit_library = load_suit_library(template_set)

    matches: List[Dict[str, Any]] = []
    recognized_cards: List[str] = []

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)

    for index, card_image in enumerate(card_images):
        if debug_dir is not None:
            card_image.save(debug_dir / f"{prefix}_{index}.png")

        if card_recognizer == "mobile_ocr_suit":
            match_payload = recognize_mobile_card(card_image, suit_library, debug_dir, prefix, index)
        else:
            match_payload = recognize_template_card(card_image, library)

        matches.append({"index": index, **match_payload})
        if match_payload["code"]:
            recognized_cards.append(match_payload["code"])

    return {
        "cards": recognized_cards,
        "matches": matches,
        "template_set": template_set,
        "template_count": len(library.templates),
    }


# 使用完整卡牌模板识别单张牌。
def recognize_template_card(card_image: Image.Image, library: CardTemplateLibrary) -> Dict[str, Any]:
    match = library.match(card_image)
    if match is None:
        return {"code": None, "score": None, "template_path": None}
    return {
        "code": match.code,
        "score": match.score,
        "template_path": match.template_path,
    }


# 使用牌点 OCR 和花色模板识别大图模式中的单张牌。
def recognize_mobile_card(
    card_image: Image.Image,
    suit_library: SuitTemplateLibrary,
    debug_dir: Optional[Path],
    prefix: str,
    index: int,
) -> Dict[str, Any]:
    rank_result = recognize_rank_with_ocr(
        card_image,
        debug_dir / f"{prefix}_{index}_rank" if debug_dir is not None else None,
    )
    suit_crop = extract_suit_crop(card_image)
    suit_by_color = classify_suit_by_color(suit_crop)
    suit_match = suit_library.match(suit_crop)

    if debug_dir is not None:
        suit_crop.save(debug_dir / f"{prefix}_{index}_suit.png")

    code = None
    resolved_suit = suit_by_color or (suit_match.suit if suit_match is not None else None)
    if rank_result["rank"] and resolved_suit:
        code = f"{rank_result['rank']}{resolved_suit}"

    score = None
    if rank_result["confidence"] is not None:
        suit_score = suit_match.score if suit_match is not None else 0.8
        score = round((float(rank_result["confidence"]) + suit_score) / 2, 4)

    return {
        "code": code,
        "score": score,
        "template_path": suit_match.template_path if suit_match is not None else None,
        "rank_text": rank_result["raw_text"],
        "rank_confidence": rank_result["confidence"],
        "suit": resolved_suit,
        "suit_score": suit_match.score if suit_match is not None else None,
        "suit_method": "color" if suit_by_color else "template",
    }


# 根据亮色列分布，把一整组牌拆分成多张单牌图片。
def split_cards_from_group(group_image: Image.Image) -> List[Image.Image]:
    gray = ImageOps.grayscale(group_image)
    width, height = gray.size
    threshold = 130
    min_active_rows = max(3, int(height * 0.35))

    active_columns: List[bool] = []
    for x in range(width):
        active_pixels = 0
        for y in range(height):
            if gray.getpixel((x, y)) >= threshold:
                active_pixels += 1
        active_columns.append(active_pixels >= min_active_rows)

    segments = extract_runs(active_columns, minimum_width=6)
    card_images: List[Image.Image] = []
    for start, end in segments:
        top, bottom = detect_vertical_bounds(gray, start, end, threshold)
        if bottom - top < 10:
            continue
        crop = group_image.crop((start, top, end, bottom))
        crop = trim_background(crop, threshold)
        card_images.append(crop)
    return card_images


# 从布尔序列中提取连续有效区间。
def extract_runs(values: List[bool], minimum_width: int) -> List[tuple[int, int]]:
    runs: List[tuple[int, int]] = []
    in_run = False
    start = 0
    for index, flag in enumerate(values):
        if flag and not in_run:
            in_run = True
            start = index
        elif not flag and in_run:
            if index - start >= minimum_width:
                runs.append((start, index))
            in_run = False
    if in_run and len(values) - start >= minimum_width:
        runs.append((start, len(values)))
    return runs


# 在单张牌的横向范围内，估算纵向内容边界。
def detect_vertical_bounds(gray: Image.Image, start: int, end: int, threshold: int) -> tuple[int, int]:
    width = end - start
    min_active_cols = max(3, int(width * 0.35))
    rows: List[int] = []
    for y in range(gray.height):
        active_pixels = 0
        for x in range(start, end):
            if gray.getpixel((x, y)) >= threshold:
                active_pixels += 1
        if active_pixels >= min_active_cols:
            rows.append(y)
    if not rows:
        return 0, gray.height
    top = max(0, min(rows) - 1)
    bottom = min(gray.height, max(rows) + 2)
    return top, bottom


# 去掉单张牌图片四周的空白背景。
def trim_background(card_image: Image.Image, threshold: int) -> Image.Image:
    gray = ImageOps.grayscale(card_image)
    xs: List[int] = []
    ys: List[int] = []
    for y in range(gray.height):
        for x in range(gray.width):
            if gray.getpixel((x, y)) >= threshold:
                xs.append(x)
                ys.append(y)
    if not xs or not ys:
        return card_image
    left = max(0, min(xs) - 1)
    right = min(gray.width, max(xs) + 2)
    top = max(0, min(ys) - 1)
    bottom = min(gray.height, max(ys) + 2)
    return card_image.crop((left, top, right, bottom))


# 裁切出适合 OCR 的牌点区域。
def extract_rank_crop(card_image: Image.Image) -> Image.Image:
    width, height = card_image.size
    return card_image.crop((0, 0, int(width * 0.72), int(height * 0.78)))


# 裁切出适合花色模板匹配的中心图标区域。
def extract_suit_crop(card_image: Image.Image) -> Image.Image:
    width, height = card_image.size
    crop = card_image.crop(
        (
            int(width * 0.22),
            int(height * 0.55),
            int(width * 0.78),
            int(height * 0.95),
        )
    )
    return trim_dark_foreground(crop)


# 识别单张牌的牌点。
def recognize_rank_with_ocr(
    card_image: Image.Image,
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    engine = load_ocr_engine()
    if engine is None:
        return {"rank": None, "raw_text": None, "confidence": None}

    rank_crop = extract_rank_crop(card_image)
    variants = generate_text_variants(rank_crop)
    best_rank = None
    best_text = None
    best_confidence = 0.0

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)
        rank_crop.save(debug_dir / "rank_crop.png")

    for variant_name, variant_image in variants:
        ocr_result = run_ocr_on_image(variant_image, debug_dir, variant_name, engine)
        if not ocr_result:
            continue
        for _, text, confidence in ocr_result:
            rank = normalize_rank_text(text)
            if rank is None:
                continue
            if float(confidence) >= best_confidence:
                best_rank = rank
                best_text = clean_ocr_text(text)
                best_confidence = float(confidence)
                if best_confidence >= 0.985:
                    break
        if best_confidence >= 0.985:
            break

    if best_rank is None:
        return {"rank": None, "raw_text": None, "confidence": None}
    return {
        "rank": best_rank,
        "raw_text": best_text,
        "confidence": round(best_confidence, 4),
    }


# 对整块牌区域执行一次 OCR，并只保留可规整成牌点的文本。
def recognize_rank_items_from_group(group_image: Image.Image) -> List[Dict[str, Any]]:
    engine = load_ocr_engine()
    if engine is None:
        return []

    result, _ = engine(pil_to_array(group_image))
    items: List[Dict[str, Any]] = []
    for box, text, confidence in result or []:
        rank = normalize_rank_text(text)
        if rank is None:
            continue
        x_values = [float(point[0]) for point in box]
        y_values = [float(point[1]) for point in box]
        items.append(
            {
                "rank": rank,
                "raw_text": clean_ocr_text(text),
                "confidence": round(float(confidence), 4),
                "x1": min(x_values),
                "y1": min(y_values),
                "x2": max(x_values),
                "y2": max(y_values),
                "cx": (min(x_values) + max(x_values)) / 2,
                "cy": (min(y_values) + max(y_values)) / 2,
            }
        )
    return items


# 从整块 OCR 结果里为单张牌挑选最合适的牌点文本。
def find_rank_item_for_card(
    items: List[Dict[str, Any]],
    card_x: int,
    card_y: int,
    card_w: int,
    card_h: int,
) -> Optional[Dict[str, Any]]:
    candidates = []
    for item in items:
        if not (
            card_x - 8 <= item["cx"] <= card_x + card_w * 0.65
            and card_y - 8 <= item["cy"] <= card_y + card_h * 0.55
        ):
            continue
        candidates.append(item)
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item["confidence"], -abs(item["cx"] - card_x)))


# 合并一组矩形框，得到覆盖全部卡位的最小外接矩形。
def merge_boxes(boxes: List[Dict[str, Any]]) -> Dict[str, int]:
    x1 = min(int(box["x"]) for box in boxes)
    y1 = min(int(box["y"]) for box in boxes)
    x2 = max(int(box["x"]) + int(box["w"]) for box in boxes)
    y2 = max(int(box["y"]) + int(box["h"]) for box in boxes)
    return {
        "x": x1,
        "y": y1,
        "w": x2 - x1,
        "h": y2 - y1,
    }


# 规整 OCR 识别出的牌点文字。
def normalize_rank_text(text: str) -> Optional[str]:
    cleaned = clean_ocr_text(text)
    if cleaned is None:
        return None

    value = (
        cleaned.upper()
        .replace("O", "0")
        .replace("I", "1")
        .replace("L", "1")
        .replace("T0", "10")
    )
    if value in {"10", "IO", "1O"}:
        return "T"
    if value in {"A", "K", "Q", "J"}:
        return value
    if value.isdigit() and 2 <= int(value) <= 9:
        return value
    return None


# 把花色区域中的深色前景从白底中裁出来。
def trim_dark_foreground(image: Image.Image) -> Image.Image:
    gray = ImageOps.grayscale(image)
    xs: List[int] = []
    ys: List[int] = []
    for y in range(gray.height):
        for x in range(gray.width):
            if gray.getpixel((x, y)) <= 235:
                xs.append(x)
                ys.append(y)
    if not xs or not ys:
        return image
    left = max(0, min(xs) - 1)
    right = min(gray.width, max(xs) + 2)
    top = max(0, min(ys) - 1)
    bottom = min(gray.height, max(ys) + 2)
    return image.crop((left, top, right, bottom))


# 根据花色图标的主色调快速判断花色。
def classify_suit_by_color(image: Image.Image) -> Optional[str]:
    pixels: List[tuple[int, int, int]] = []
    for red, green, blue in list(image.convert("RGB").getdata()):
        if min(red, green, blue) >= 235:
            continue
        pixels.append((red, green, blue))

    if not pixels:
        return None

    avg_red = sum(pixel[0] for pixel in pixels) / len(pixels)
    avg_green = sum(pixel[1] for pixel in pixels) / len(pixels)
    avg_blue = sum(pixel[2] for pixel in pixels) / len(pixels)
    color_span = max(avg_red, avg_green, avg_blue) - min(avg_red, avg_green, avg_blue)

    if color_span <= 8:
        return "S"
    if avg_green > avg_red + 12 and avg_green > avg_blue + 8:
        return "C"
    if avg_blue > avg_red + 12 and avg_blue >= avg_green:
        return "D"
    if avg_red > avg_green + 10 and avg_red > avg_blue + 10:
        return "H"
    if color_span <= 15:
        return "S"
    return None


# 将图片灰度化、拉伸对比度并缩放到统一尺寸。
def preprocess_for_compare(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    prepared = ImageOps.grayscale(image)
    prepared = ImageOps.autocontrast(prepared)
    return prepared.resize(size, Image.Resampling.BILINEAR)


# 计算两张图片逐像素的相似度分数。
def similarity_score(left: Image.Image, right: Image.Image) -> float:
    target_size = right.size
    prepared_left = preprocess_for_compare(left, target_size)
    prepared_right = preprocess_for_compare(right, target_size)

    diff_total = 0
    pixel_count = target_size[0] * target_size[1]
    for y in range(target_size[1]):
        for x in range(target_size[0]):
            diff_total += abs(prepared_left.getpixel((x, y)) - prepared_right.getpixel((x, y)))

    normalized_diff = diff_total / (255 * pixel_count)
    return max(0.0, 1.0 - normalized_diff)
