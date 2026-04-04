# Texas Poker Image Parser

这个项目用于把固定布局的德州扑克桌面截图解析成结构化 JSON。

## 目标

- 输入一张截图
- 按预定义坐标裁切关键区域
- 识别牌面、筹码、下注、状态、行动位
- 输出统一 JSON

## 推荐目录结构

```text
D:\MyProject
├─ README.md
├─ requirements.txt
├─ configs
│  ├─ tables
│  │  ├─ layout_index.json
│  │  ├─ default_8max.json
│  │  └─ app_variant_a_8max.json
│  └─ fields
│     └─ status_map.json
├─ samples
│  ├─ raw
│  └─ debug
├─ src
│  └─ poker_vision
│     ├─ __init__.py
│     ├─ cli.py
│     ├─ schema.py
│     ├─ parser.py
│     ├─ recognizers
│     │  ├─ __init__.py
│     │  ├─ cards.py
│     │  ├─ chips.py
│     │  ├─ status.py
│     │  └─ table.py
│     └─ utils
│        ├─ __init__.py
│        ├─ image.py
│        └─ io.py
└─ tests
   └─ test_layout_loading.py
```

## 设计原则

- `configs/tables/`：放桌面布局坐标。以后换分辨率、换客户端、换座位数，不改老配置，而是新增一个布局配置文件。
- `configs/tables/layout_index.json`：放布局索引。程序先选布局，再按该布局的坐标裁图。
- `recognizers/`：按识别能力拆分，不把所有逻辑塞进一个文件。
- `samples/raw/`：原始截图。
- `samples/debug/`：运行时导出的裁切图，方便排查识别错误。
- `schema.py`：统一输出格式，避免后续字段漂移。

## 动态扩展方式

错误方式：

- 图片位置变了，直接修改 `default_8max.json`

正确方式：

- 保留 `default_8max.json`
- 新增一个比如 `app_variant_a_8max.json`
- 在 `layout_index.json` 里登记它的名称、适用分辨率、客户端特征
- 运行时按名称选择，或者后面做自动匹配

这样可以保证：

- 老截图仍然可解析
- 新截图单独走新布局
- 多客户端/多分辨率可以共存
- 识别问题更容易回溯

## 下一步建议

1. 先把当前这套截图布局固化成 `default_8max.json`
2. 再准备一个 `layout_index.json` 作为布局注册表
3. 以后遇到新布局时，新增一个配置文件，而不是修改旧文件
4. 实现固定坐标裁切
5. 先做基础版解析：
   - hero 手牌
   - 公共牌
   - 底池
   - 当前下注
   - 各座位筹码
   - 各座位是否为空
6. 再补状态识别：
   - active
   - folded
   - all-in
   - empty
   - sitting-out
