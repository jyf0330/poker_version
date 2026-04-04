from __future__ import annotations

import json
import threading
from pathlib import Path
from tkinter import END, StringVar, Tk, filedialog, messagebox
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from PIL import Image

from poker_vision.app.parse_table import parse_image
from poker_vision.services.layouts import LAYOUT_INDEX_PATH
from poker_vision.utils.io import load_json


class PokerVisionGui:
    # 创建测试界面，支持选图、自动匹配布局、解析、复制和保存 JSON。
    def __init__(self) -> None:
        self.root = Tk()
        self.root.title("德州扑克截图测试工具")
        self.root.geometry("980x720")

        self.layout_entries = self.load_layout_entries()
        self.image_path = StringVar()
        self.layout_name = StringVar(value=self.default_layout_name())
        self.status_text = StringVar(value="请选择图片，然后点击开始解析。")
        self.last_json_text = ""

        self.parse_button: ttk.Button | None = None
        self.layout_box: ttk.Combobox | None = None
        self.output_box: ScrolledText | None = None

        self.build_ui()

    # 读取布局索引中的所有布局定义。
    def load_layout_entries(self) -> list[dict]:
        index = load_json(LAYOUT_INDEX_PATH)
        return list(index.get("layouts", []))

    # 返回可选布局名称列表，并把当前主布局放在最前面。
    def available_layout_names(self) -> list[str]:
        names = [str(item["name"]) for item in self.layout_entries if item.get("name")]
        if "wepoker_mobile_8max" not in names:
            return names
        return ["wepoker_mobile_8max"] + [name for name in names if name != "wepoker_mobile_8max"]

    # 返回默认布局名称，优先使用 WePoker 长图布局。
    def default_layout_name(self) -> str:
        names = self.available_layout_names()
        if "wepoker_mobile_8max" in names:
            return "wepoker_mobile_8max"
        index = load_json(LAYOUT_INDEX_PATH)
        if index.get("default") in names:
            return str(index["default"])
        return names[0] if names else ""

    # 搭建窗口控件。
    def build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=12)
        container.pack(fill="both", expand=True)

        file_row = ttk.Frame(container)
        file_row.pack(fill="x", pady=(0, 10))
        ttk.Label(file_row, text="图片路径").pack(side="left")
        ttk.Entry(file_row, textvariable=self.image_path).pack(
            side="left",
            fill="x",
            expand=True,
            padx=8,
        )
        ttk.Button(file_row, text="选择图片", command=self.select_image).pack(side="left")

        action_row = ttk.Frame(container)
        action_row.pack(fill="x", pady=(0, 10))
        ttk.Label(action_row, text="布局").pack(side="left")
        self.layout_box = ttk.Combobox(
            action_row,
            textvariable=self.layout_name,
            values=self.available_layout_names(),
            state="readonly",
            width=28,
        )
        self.layout_box.pack(side="left", padx=(8, 16))

        self.parse_button = ttk.Button(action_row, text="开始解析", command=self.start_parse)
        self.parse_button.pack(side="left")
        ttk.Button(action_row, text="保存 JSON", command=self.save_json).pack(side="left", padx=8)
        ttk.Button(action_row, text="复制 JSON", command=self.copy_json).pack(side="left")
        ttk.Button(action_row, text="清空结果", command=self.clear_output).pack(side="left", padx=(8, 0))

        ttk.Label(container, textvariable=self.status_text).pack(anchor="w", pady=(0, 8))

        self.output_box = ScrolledText(container, wrap="word", font=("Consolas", 10))
        self.output_box.pack(fill="both", expand=True)

    # 选择待解析图片，并根据图片尺寸自动切换到合适布局。
    def select_image(self) -> None:
        path = filedialog.askopenfilename(
            title="选择德州扑克截图",
            filetypes=[
                ("图片文件", "*.png;*.jpg;*.jpeg;*.bmp;*.webp"),
                ("所有文件", "*.*"),
            ],
        )
        if not path:
            return

        self.image_path.set(path)
        guessed_layout = self.auto_select_layout_for_image(Path(path))
        if guessed_layout:
            self.status_text.set(f"已选择图片，并自动匹配布局：{guessed_layout}")
            return
        self.status_text.set("已选择图片，但没有匹配到布局，请手动确认后再解析。")

    # 根据图片尺寸自动选择布局，并同步到界面。
    def auto_select_layout_for_image(self, image_path: Path) -> str | None:
        guessed_layout = self.guess_layout_name_for_image(image_path)
        if guessed_layout:
            self.layout_name.set(guessed_layout)
        return guessed_layout

    # 根据图片尺寸猜测最合适的布局名称。
    def guess_layout_name_for_image(self, image_path: Path) -> str | None:
        try:
            with Image.open(image_path) as image:
                width, height = image.size
        except OSError:
            return None
        return self.guess_layout_name_for_size(width, height)

    # 根据宽高先做精确匹配，再做范围匹配。
    def guess_layout_name_for_size(self, width: int, height: int) -> str | None:
        for entry in self.layout_entries:
            size = entry.get("image_size")
            if size and width == int(size.get("width", -1)) and height == int(size.get("height", -1)):
                return str(entry["name"])

        for entry in self.layout_entries:
            bounds = entry.get("image_bounds")
            if bounds and self.in_bounds(width, height, bounds):
                return str(entry["name"])

        return None

    # 判断图片尺寸是否落在布局允许的范围内。
    def in_bounds(self, width: int, height: int, bounds: dict) -> bool:
        return (
            int(bounds.get("min_width", 0)) <= width <= int(bounds.get("max_width", width))
            and int(bounds.get("min_height", 0)) <= height <= int(bounds.get("max_height", height))
        )

    # 判断当前布局是否与图片尺寸兼容。
    def layout_matches_image(self, layout_name: str, image_path: Path) -> bool:
        try:
            with Image.open(image_path) as image:
                width, height = image.size
        except OSError:
            return False

        for entry in self.layout_entries:
            if str(entry.get("name")) != layout_name:
                continue
            size = entry.get("image_size")
            if size:
                return width == int(size.get("width", -1)) and height == int(size.get("height", -1))
            bounds = entry.get("image_bounds")
            if bounds:
                return self.in_bounds(width, height, bounds)
            return False
        return False

    # 异步启动解析，避免界面卡住。
    def start_parse(self) -> None:
        image_path_text = self.image_path.get().strip()
        if not image_path_text:
            messagebox.showwarning("缺少图片", "请先选择一张图片。")
            return

        image_path = Path(image_path_text)
        layout_name = self.layout_name.get().strip() or self.default_layout_name()
        guessed_layout = self.guess_layout_name_for_image(image_path)

        if guessed_layout and not self.layout_matches_image(layout_name, image_path):
            layout_name = guessed_layout
            self.layout_name.set(layout_name)

        if self.parse_button is not None:
            self.parse_button.config(state="disabled")
        self.status_text.set(f"正在解析，当前布局：{layout_name}")
        self.write_output("")

        worker = threading.Thread(
            target=self.parse_in_background,
            args=(image_path, layout_name),
            daemon=True,
        )
        worker.start()

    # 在后台执行解析。
    def parse_in_background(self, image_path: Path, layout_name: str) -> None:
        try:
            result = parse_image(image_path=image_path, layout_path=None, layout_name=layout_name)
        except Exception as exc:  # pragma: no cover
            self.root.after(0, self.on_parse_error, str(exc), image_path)
            return
        self.root.after(0, self.on_parse_success, result)

    # 解析成功后显示 JSON。
    def on_parse_success(self, result: str) -> None:
        self.last_json_text = self.pretty_json(result)
        self.write_output(self.last_json_text)
        self.status_text.set("解析完成。")
        if self.parse_button is not None:
            self.parse_button.config(state="normal")

    # 解析失败后提示错误，并尽量给出更友好的布局建议。
    def on_parse_error(self, message: str, image_path: Path) -> None:
        self.status_text.set("解析失败，请检查图片或布局配置。")
        if self.parse_button is not None:
            self.parse_button.config(state="normal")

        guessed_layout = self.guess_layout_name_for_image(image_path)
        if guessed_layout and guessed_layout != self.layout_name.get().strip():
            self.layout_name.set(guessed_layout)
            message = f"{message}\n\n建议布局：{guessed_layout}"

        messagebox.showerror("解析失败", message)

    # 美化 JSON 显示。
    def pretty_json(self, value: str) -> str:
        try:
            return json.dumps(json.loads(value), ensure_ascii=False, indent=2)
        except json.JSONDecodeError:
            return value

    # 把文本写入输出框。
    def write_output(self, text: str) -> None:
        if self.output_box is None:
            return
        self.output_box.delete("1.0", END)
        self.output_box.insert("1.0", text)

    # 清空当前结果。
    def clear_output(self) -> None:
        self.last_json_text = ""
        self.write_output("")
        self.status_text.set("结果已清空。")

    # 保存当前 JSON 到文件。
    def save_json(self) -> None:
        if not self.last_json_text:
            messagebox.showinfo("暂无结果", "请先完成一次解析。")
            return

        target = filedialog.asksaveasfilename(
            title="保存 JSON",
            defaultextension=".json",
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")],
        )
        if not target:
            return

        Path(target).write_text(self.last_json_text, encoding="utf-8")
        self.status_text.set(f"已保存到：{target}")

    # 把当前 JSON 复制到剪贴板。
    def copy_json(self) -> None:
        if not self.last_json_text:
            messagebox.showinfo("暂无结果", "请先完成一次解析。")
            return

        self.root.clipboard_clear()
        self.root.clipboard_append(self.last_json_text)
        self.root.update()
        self.status_text.set("JSON 已复制到剪贴板。")

    # 启动图形界面。
    def run(self) -> None:
        self.root.mainloop()


# 启动测试界面。
def main() -> None:
    PokerVisionGui().run()


if __name__ == "__main__":
    main()
