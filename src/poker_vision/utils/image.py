from pathlib import Path
from typing import Any, Dict

from PIL import Image


# 从磁盘读取图片文件。
def load_image(path: Path) -> Image.Image:
    return Image.open(path)


# 按布局中的矩形框参数裁切图片。
def crop_box(image: Image.Image, box: Dict[str, Any]) -> Image.Image:
    x = int(box["x"])
    y = int(box["y"])
    w = int(box["w"])
    h = int(box["h"])
    return image.crop((x, y, x + w, y + h))
