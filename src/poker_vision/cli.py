from pathlib import Path
import argparse

from poker_vision.parser import parse_image


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse poker table screenshot into JSON.")
    parser.add_argument("image", type=Path, help="Path to screenshot image")
    parser.add_argument(
        "--layout",
        type=Path,
        default=None,
        help="Path to a specific layout config JSON",
    )
    parser.add_argument(
        "--layout-name",
        default="default_8max",
        help="Layout name registered in configs/tables/layout_index.json",
    )
    args = parser.parse_args()
    print(parse_image(args.image, args.layout, args.layout_name))


if __name__ == "__main__":
    main()
