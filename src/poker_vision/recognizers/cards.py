from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageOps

from poker_vision.utils.image import crop_box


PROJECT_ROOT = Path(__file__).resolve().parents[3]
CARD_TEMPLATE_ROOT = PROJECT_ROOT / "assets" / "templates" / "cards"


@dataclass
class CardMatch:
    code: str
    score: float
    template_path: str


class CardTemplateLibrary:
    def __init__(self, template_dir: Path) -> None:
        self.template_dir = template_dir
        self.templates = self._load_templates(template_dir)

    @property
    def available(self) -> bool:
        return bool(self.templates)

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
    def _load_templates(template_dir: Path) -> List[tuple[str, Path, Image.Image]]:
        if not template_dir.exists():
            return []

        templates: List[tuple[str, Path, Image.Image]] = []
        for path in sorted(template_dir.glob("*.png")):
            code = path.stem.upper()
            image = Image.open(path)
            templates.append((code, path, image))
        return templates


@lru_cache(maxsize=16)
def load_card_library(template_set: str) -> CardTemplateLibrary:
    template_dir = CARD_TEMPLATE_ROOT / template_set / "full"
    return CardTemplateLibrary(template_dir)


def recognize_hero_cards(
    image: Image.Image,
    layout: Dict[str, Any],
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    regions = layout.get("regions", {})
    group_box = regions.get("hero_cards_group")
    if not group_box:
        return {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}

    group_image = crop_box(image, group_box)
    template_set = layout.get("template_set") or layout.get("layout_name", "default_8max")
    return recognize_cards_from_group_image(
        group_image=group_image,
        template_set=template_set,
        debug_dir=debug_dir,
        prefix="hero_card",
    )


def recognize_board_cards(
    image: Image.Image,
    layout: Dict[str, Any],
    debug_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    regions = layout.get("regions", {})
    group_box = regions.get("board_cards_group")
    if not group_box:
        return {"cards": [], "matches": [], "template_set": layout.get("template_set", "")}

    group_image = crop_box(image, group_box)
    template_set = layout.get("template_set") or layout.get("layout_name", "default_8max")
    return recognize_cards_from_group_image(
        group_image=group_image,
        template_set=template_set,
        debug_dir=debug_dir,
        prefix="board_card",
    )


def recognize_cards_from_group_image(
    group_image: Image.Image,
    template_set: str,
    debug_dir: Optional[Path] = None,
    prefix: str = "card",
) -> Dict[str, Any]:
    cards = split_cards_from_group(group_image)
    library = load_card_library(template_set)

    matches: List[Dict[str, Any]] = []
    recognized_cards: List[str] = []

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)

    for index, card_image in enumerate(cards):
        if debug_dir is not None:
            card_image.save(debug_dir / f"{prefix}_{index}.png")
        match = library.match(card_image)
        if match is None:
            matches.append({"index": index, "code": None, "score": None, "template_path": None})
            continue
        recognized_cards.append(match.code)
        matches.append(
            {
                "index": index,
                "code": match.code,
                "score": match.score,
                "template_path": match.template_path,
            }
        )

    return {
        "cards": recognized_cards,
        "matches": matches,
        "template_set": template_set,
        "template_count": len(library.templates),
    }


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


def preprocess_for_compare(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    prepared = ImageOps.grayscale(image)
    prepared = ImageOps.autocontrast(prepared)
    return prepared.resize(size, Image.Resampling.BILINEAR)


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
