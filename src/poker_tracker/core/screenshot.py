from poker_vision.services.debug_exports import (
    DEBUG_ROOT,
    export_debug_crops,
    export_named_regions,
    export_seat_regions,
    save_region_crop,
    summarize_crops,
)
from poker_vision.utils.image import crop_box, load_image


# 从磁盘读取一张扑克桌面截图。
def load_screenshot(path):
    return load_image(path)


# 按矩形区域裁切截图。
def crop_region(image, box):
    return crop_box(image, box)


__all__ = [
    "DEBUG_ROOT",
    "crop_region",
    "export_debug_crops",
    "export_named_regions",
    "export_seat_regions",
    "load_screenshot",
    "save_region_crop",
    "summarize_crops",
]
