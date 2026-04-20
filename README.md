# 德州扑克桌面状态追踪项目

这个项目用于把固定布局的德州扑克桌面截图解析成结构化 `JSON`，并收敛到统一的 `poker_tracker` 对外入口，目标是做到：

- 输入一张截图
- 按布局配置自动裁切关键区域
- 识别公共牌、手牌、筹码、底池、下注、玩家状态
- 输出统一格式的结果，方便后续程序直接消费

## 当前能力

当前已经支持两类思路：

- 小图固定坐标布局：适合最早那批尺寸固定的样例
- `WePoker` 手机长图布局：以桌面中心的 `WePoker` 位置为锚点，按相对偏移描述区域

当前主推布局是：

- `wepoker_mobile_8max`

这套布局已经可以直接解析你当前提供的手机长图样例，输出完整的 `JSON` 结构，包含：

- `stage`
- `board`
- `pot`
- `current_bet`
- `action_on`
- `hero`
- `players`

## 当前包边界

- `poker_tracker` 是当前唯一主包和推荐入口
- `poker_vision` 暂时保留为兼容层，内部识别实现仍主要位于这里
- `thread_notify` 是中性的线程通知工具包，不再挂在扑克领域包名下
- `openai_usage_widget` 是独立小工具，不属于扑克解析主流程

这意味着：

- 新代码、新脚本、新文档优先引用 `poker_tracker`
- 老入口可以继续用，但不再作为主叙事继续扩张
- 后续重构目标是把兼容层继续压薄，而不是再增加第三套入口

## 目录说明

```text
D:\MyProject
├─ README.md
├─ CHANGELOG.md
├─ pyproject.toml
├─ requirements.txt
├─ artifacts
│  ├─ logs
│  ├─ releases
│  └─ tmp
├─ backups
│  └─ context_menu
├─ configs
│  └─ tables
│     ├─ layout_index.json
│     ├─ default_8max.json
│     ├─ app_variant_a_8max.json
│     └─ wepoker_mobile_8max.json
├─ reports
│  └─ skills_inventory
├─ research
│  ├─ notebooks
│  └─ workbench
├─ assets
│  └─ templates
│     ├─ cards
│     ├─ digits
│     └─ suits
├─ samples
│  ├─ raw
│  ├─ output
│  └─ debug
├─ src
│  ├─ poker_tracker
│  │  ├─ main.py
│  │  ├─ core
│  │  ├─ model
│  │  ├─ storage
│  │  └─ ui
│  ├─ poker_vision
│  │  ├─ cli.py
│  │  ├─ parser.py
│  │  ├─ app
│  │  ├─ domain
│  │  ├─ recognizers
│  │  ├─ services
│  │  ├─ thread_notify
│  │  └─ utils
│  ├─ thread_notify
│  └─ openai_usage_widget
├─ tools
│  └─ windows
└─ tests
```

根目录整理后的约定：

- 用户常用启动器仍放在根目录，方便双击启动
- Windows 维护脚本统一放到 `tools/windows/`
- 临时文件和日志统一落到 `artifacts/`
- 发布产物统一放到 `artifacts/releases/`
- 备份类目录统一放到 `backups/`
- 一次性分析报告统一放到 `reports/`
- notebook 和实验性工作台统一放到 `research/`

## 布局设计原则

- 所有布局都放在 `configs/tables/`
- 老布局不直接改坏，新增布局配置文件来扩展
- `layout_index.json` 负责登记布局
- 新布局优先使用“锚点 + 相对偏移”写法
- `wepoker_mobile_8max` 以 `WePoker` 中心为原坐标

这样做的好处是：

- 图片位置变化时，不必改识别主逻辑
- 新客户端或新分辨率可以单独新增一套布局
- 以后扩展时主要改配置，不用大改代码

## 识别实现说明

### 1. 牌面识别

- hero 手牌支持按单牌区域直接识别
- 公共牌支持按固定槽位识别
- 大图模式下使用“牌点 OCR + 花色识别”
- 花色识别优先使用颜色规则，模板匹配作兜底

### 2. 数字识别

- 筹码、底池、下注优先走数字 OCR
- 失败时返回 `null`，避免硬猜
- 中间数字支持简单纠偏，减少上下两行读反的问题

### 3. 状态识别

- 目前主要根据整图 OCR 文本归类
- 已支持识别 `folded`、`active`、`all-in`、`sitting-out`
- 还会继续补精度

### 4. 行动位识别

- 优先根据整图中的倒计时文本推断
- 若没有可靠计时器，则返回 `null`

## 安装

建议使用 Python `3.10+`。

安装依赖：

```powershell
pip install -r requirements.txt
```

## 运行

主入口：

```powershell
$env:PYTHONPATH='D:\MyProject\src'
python -m poker_tracker.main "D:\MyProject\samples\raw\搜狗截图20260404175818.png"
```

或安装后直接用控制台命令：

```powershell
poker-tracker "D:\MyProject\samples\raw\搜狗截图20260404175818.png"
```

默认布局已经切到 `wepoker_mobile_8max`，所以手机长图样例可以直接跑通；如果要显式指定别的布局，继续传 `--layout-name` 即可。

兼容入口仍保留：

```powershell
$env:PYTHONPATH='D:\MyProject\src'
python -m poker_vision.cli "D:\MyProject\samples\raw\搜狗截图20260404175818.png" --layout-name wepoker_mobile_8max
```

图形测试界面仍然可用：

```powershell
$env:PYTHONPATH='D:\MyProject\src'
python -m poker_vision.gui
```

如果你更习惯双击启动，也可以直接运行：

```text
D:\MyProject\启动测试界面.bat
```

## OpenAI 用量桌面悬浮窗

如果你想在桌面上常驻查看 OpenAI 用量，可以运行这个独立小工具：

```text
D:\MyProject\启动OpenAI额度桌面悬浮窗.bat
```

或命令行启动：

```powershell
$env:PYTHONPATH='D:\MyProject\src'
python -m openai_usage_widget.app
```

这个窗口会显示：

- 今日成本
- 近 7 天成本
- 本月成本
- 月预算剩余（如果你设置了月预算）

注意：

- 这个工具读取的是 OpenAI 官方组织成本接口
- 通常需要 `Admin API Key`
- 普通项目 Key 很可能会返回 `401/403`
- 官方目前没有稳定公开的“剩余额度余额”接口，所以这里显示的是“成本/预算剩余”，不是账号余额

这个工具与扑克解析主链路解耦，后续如果继续演进，优先按独立子项目对待。

界面里已经提供：

- `选择图片`
- `开始解析`
- `保存 JSON`
- `清空结果`

如果要把结果保存到文件：

```powershell
$env:PYTHONPATH='D:\MyProject\src'
python -m poker_tracker.main "D:\MyProject\samples\raw\搜狗截图20260404175818.png" | Out-File -Encoding utf8 D:\MyProject\samples\output\result.json
```

## 示例输出

项目里已经附带本轮样例输出，可参考：

- `samples/output/搜狗截图20260404172516.json`
- `samples/output/搜狗截图20260404175818.json`
- `samples/output/搜狗截图20260404175900.json`

## 当前已知问题

- 中文昵称在部分终端预览里可能显示乱码，但文件会按 `utf-8` 输出
- 个别位置的 `status` 仍可能回落到 `unknown`
- 某些截图中 `current_bet` 仍需要继续做更细的规则纠偏

## 后续建议

下一阶段建议继续做这几件事：

1. 补齐昵称识别稳定性
2. 继续细化状态识别
3. 增加更多布局配置
4. 为关键布局补自动化测试样例

详细更新记录见：

- `CHANGELOG.md`
