# Card Templates

这里专门放卡牌模板图。

推荐结构：

```text
assets/templates/cards
├─ README.md
└─ default_8max
   ├─ manifest.json
   └─ full
      ├─ AH.png
      ├─ KD.png
      ├─ 3H.png
      └─ 2C.png
```

说明：

- 一个文件对应一张完整卡牌模板
- 文件名直接用牌编码，例如 `3H.png`、`QS.png`、`TC.png`
- 程序会把截图里裁切出的整张牌和这些模板逐一比对
- 同一套布局用同一个模板集
- 新布局可以新增一个新的模板集目录，不要覆盖旧模板

后续扩展建议：

- 数字也可以用同样思路做 `assets/templates/digits/`
- 玩家状态可以做 `assets/templates/status/`

