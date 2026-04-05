from __future__ import annotations

import argparse
from pathlib import Path

from poker_vision.app.parse_table import parse_image


# 解析命令行参数，并把截图转换成 JSON 输出。
def main() -> None:
    parser = argparse.ArgumentParser(description="把德州扑克桌面截图解析成 JSON。")
    parser.add_argument("image", type=Path, help="截图路径")
    parser.add_argument(
        "--layout",
        type=Path,
        default=None,
        help="指定某个布局配置文件路径",
    )
    parser.add_argument(
        "--layout-name",
        default="wepoker_mobile_8max",
        help="在 configs/tables/layout_index.json 中登记过的布局名称",
    )
    args = parser.parse_args()
    print(parse_image(args.image, args.layout, args.layout_name))


if __name__ == "__main__":
    main()
