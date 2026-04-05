from poker_vision.services.layouts import load_layout, resolve_layout_path


# 验证可以通过布局名称解析到默认布局文件。
def test_resolve_layout_by_name() -> None:
    path = resolve_layout_path(None, "default_8max")
    assert path.name == "default_8max.json"


# 验证布局继承加载后仍能保留父布局区域定义。
def test_load_layout_supports_inheritance() -> None:
    path = resolve_layout_path(None, "app_variant_a_8max")
    layout = load_layout(path)
    assert layout["layout_name"] == "app_variant_a_8max"
    assert "hero_cards" in layout["regions"]
