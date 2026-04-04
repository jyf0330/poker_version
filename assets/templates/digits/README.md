# Digit Templates

这里放数字模板。

推荐结构：

```text
assets/templates/digits
└─ default_8max
   ├─ manifest.json
   └─ white_on_dark
      ├─ 0_top_a.png
      ├─ 1_right_a.png
      ├─ 3_left_a.png
      ├─ 6_top_a.png
      └─ 9_right_a.png
```

说明：

- 文件名首字符就是数字标签
- 同一个数字可以放多个变体模板
- 当前先针对黑底白字的筹码数字条
- 后续可以再补 `white_on_blue`、`bet_digits` 等子集

