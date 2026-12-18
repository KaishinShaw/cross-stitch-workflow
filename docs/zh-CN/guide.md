# 从图片到上布

[English](../en/guide.md) · [构建方法](../../README.zh-CN.md) · [格式与验收](verification.md)

在 Linux x86-64 上使用可信的本地文件。执行 `docker/check` 后，从仓库根目录运行下列命令。助手会临时隔离编辑器配置，转换时无需图形桌面、账号或联网。自定义构建目录时，将 `CSW_BUILD` 设为构建目录的绝对路径。

## 绣一幅虞美人

```sh
demo=$(examples/render zh-CN)
printf '%s\n' "$demo"
./cross-stitch inspect "$demo/poppies.kxs"
```

脚本每次都在 `build/` 下新建独立目录并打印路径。构建检查另用临时样例。用 KXStitch 3.0.0 打开 **poppies.kxs**。子目录 `poppies-zh-CN` 里有两套各六页的 A4 图纸、OXS 文件、仿真预览及线表。每次修订请使用新的导出目录。英文图纸用 `examples/render en` 生成。

图样共 80 × 104 格，使用 10 种绣线。按每英寸 14 格计算，尺寸约 14.5 × 18.9 厘米，未计装框余量。先按封面摆正绣布、标出中心，再找到四张分图。页眉的格号从 1 开始，网格线旁的数字从 0 起算，代表已经跨过的格数。接图处重叠三格，重复部分只绣一次。

开绣前先看线表。大符号代表全针，小符号表示对应角。同色两个对角合成一针半针，三个角合成一针 3/4 针。相邻两角保留两针 1/4 针。回针按线型区分颜色，带圈的符号表示法式结。先完成底针，最后处理回针与法式结。

## 准备图片

```sh
./cross-stitch prepare photo.jpg --width 120 --height 160 --colors 12 \
  --fractionals --output build/review.png
./cross-stitch create build/review.png --exact-palette --fractionals \
  --ct 14 --output build/design.kxs
```

启用分数针后，预处理图宽高分别是成品网格的两倍。不传尺寸会保留输入像素数。只指定宽或高时保持原比例，同时传入宽高会拉伸到相应矩形。分数针输入宽高均须为偶数，建议用 sRGB 图片。

| 选项 | 行为 |
| --- | --- |
| `--colors N` | RGB 中位切分后映射 DMC，最多 N 色。默认 12，最大 140。 |
| `--palette 310,01,B5200` | 在指定线号内匹配，区分大小写并保留前导零。 |
| `--exact-palette` | 按原始 DMC RGB 值导入。遇到未知实色、半透明像素或缩放要求会报错。 |

普通模式将 Alpha 低于 128 的区域留白，实心白保留为颜色。浅纸背景可加 `--preset ink-wash` 去掉低饱和浅色、压深墨色并清理孤点。请检查细线与高光。像素匹配默认使用 CIEDE2000。与旧设计对照时可用 `--metric cie76` 采用 Lab 欧氏距离，并固定同一组线号。

普通输入在缩放前先将 Alpha 低于 128 的像素设为全透明，缩放后再按 128 分界。请先将 16 位 PNG、TIFF 明确转换为 8 位 sRGB，程序会拒绝可能失真的直接导入。去杂色后若底针为空，两个入口均停止。指定半针须在格内简化前就是目标单色，保护区仍不可替换。精修文件拒绝重复字段和布尔型尺寸。

## 重建与精修

```sh
./cross-stitch create examples/tiny.ppm --exact-palette \
  --edits examples/tiny-edits.json --title Diamond --output build/edited.kxs
./cross-stitch inspect build/edited.kxs --json
```

参见[第一版坐标规范](../../schemas/edits-v1.json)。尺寸按格填写。左上角为原点，向右为 x 正方向，向下为 y 正方向。坐标均为**半格整数**，每格横纵各两单位。

| 字段 | 说明 |
| --- | --- |
| size | 必填的 [宽,高]，单位为格。另设 version 为 1。 |
| protect | 保护框 [左,上,右,下]，不含右边和下边。框内禁用格内简化和指定半针替换。 |
| halves | [x,y,方向,线号]，格子左上角两坐标均为偶数。方向用正斜杠或 JSON 转义的反斜杠。只可替换已有底针的单色格。 |
| lines | 每段直回针写作 [起点x,起点y,终点x,终点y,线号]，相邻段共用端点。 |
| knots | 每颗法式结为 [x,y,线号]。 |
| strands | 以线号字符串为键，normal、half、back、knot 分别指定普通针、半针、回针、结粒的股数，范围 1–6。默认普通针两股、回针一股。 |

可选 `--simplify` 在完全覆盖的混色格内合并相近颜色。保护区在图像预处理后生效。保留原始素材，将手工精修另存为新的 KXS。再次运行 create 会替换目标文件及其中的手工修改。每次 export 都重新读取保存后的 KXS。

## 打印与交换

```sh
./cross-stitch export build/design.kxs --pdf both --paper A4 --tiles 3x3 \
  --overlap 3 --lang zh-CN --oxs --preview --floss --out build/edition-1
./cross-stitch inspect build/design.kxs --compare-oxs build/edition-1/design.oxs
```

至少选一种格式。PDF 支持 color、bw 和 both，默认自动分页。按 100% 原尺寸打印，核对 20 毫米标尺。120 × 160 格在 28CT 布上跨两线等效 14CT，成品约 21.8 × 29.0 厘米。相框可视内窗应按成品另选。

CSV 与 JSON 线表按单股长度累计，包含 20% 余量。每绞 8 米、6 股，单股总长 48 米。采购时还应考虑个人走线及藏线习惯。各针法的股数请以 KXS、PDF 和线表为准，OXS 阅读器可能忽略相关信息。

错误写入标准错误流，退出码非零。导出时先在临时目录生成整套文件，目标目录非空会停止。重试前检查资源、坐标与不支持的针法。当前支持上游 DMC 色卡和 kxstitch 符号库。预处理最多 400 万像素，预览最多 4800 万像素，横纵布目须相同且为整数，图纸最多区分五种回针线型。

## 读取编辑器保存的工程

CLI 新建工程使用每英寸格数（CT）。横纵布目必须相等。读取公制工程时，程序先找最近的 1–255 整数 CT，再反算为每厘米格数并保留一位小数。仅当反算值与文件原值完全相等时采用该 CT。例如 5.5/cm 恢复为 14 CT，6.3/cm 恢复为 16 CT，5.4/cm 无法可靠还原，会停止导出。请核对实际绣布。换算结果显示在标准错误流中，JSON 检查结果同时保留原始 `source_per_cm` 和还原后的 `ct`。成品尺寸、OXS 布目和线长都使用还原后的值。

如果调色板管理器中的普通针或回针股数与显式规则冲突，默认停止并列出线号和新旧股数。确认要采用编辑器中的值后，检查和导出时都加以下选项。

```sh
./cross-stitch inspect build/edited.kxs --json --use-gui-strands
./cross-stitch export build/edited.kxs --use-gui-strands --pdf both --lang zh-CN --oxs --floss --out build/reconciled
```

此选项只处理冲突的普通针和回针股数，保留半针与法式结的独立规则。变更仅作用于本次读取的说明与导出结果，母版保持原样。已删除色号若没有底针、回针或结粒引用，程序会发出警告并忽略其旧规则。规则本身损坏或实际针位缺色时仍会停止。

## 使用分层附件

完整主图的页码保持不变。有回针、法式结或易混淆针位时，每种打印样式会另附 `-color-layers.pdf` 或 `-bw-layers.pdf`，只列出涉及的分图。主图分图右下角的“分层附件”指向附件的独立页码。两份文件共用同一网格和重叠区，按需打印。

1. 先看**底针**页，查看被回针或结粒盖住的符号。主图中 E1 等标记对应同一分图下的**特殊针法**明细。按明细逐条绣制，即使同色对角的两枚独立四分之一针也要分开绣。行列格号从 1 开始。
2. 每张**回针**页只画一个色号，页眉注明股数。实心圆点是真实端点，页面边缘截断的线段可能在相邻页延续。纸上加深了浅色指示线，实际按 DMC 色号选线。
3. 最后看**法式结**页，在圆心落针。坐标从网格线 0 起算。重叠区出现的同一颗结只做一次。分层附件不会增加线表用量。

## 运行环境与兼容性

此版本以源码发行。仅安装 Python 包仍缺少原生助手和资源。运行 `docker/check`，或把 `CSW_BUILD` 指向已含 `bin/csw-native` 和 `share/kxstitch` 的构建目录。Python 在需要 CIEDE2000 时加载 Little CMS 2，原生助手也可能通过 ImageMagick 依赖该库。查询版本和精确预处理 PNG 时无需加载 Python 侧的色差库。

自动初选 DMC 候选色仍用 CIEDE2000。`--metric` 控制最终像素匹配。对比两种度量时建议固定色号。OXS 核对现在会区分针法，并检查必需章节、色表索引顺序和 RGB。旧版按占角比较通过的文件有可能被拒绝。本交换约定将三分之四针视为同色的半针加剩余一角。

### 股数说明与线号

每次读取都会用随构建核验的 DMC 色卡比对线号和 RGB。未知线号或色值冲突时，请在编辑器中检查原始配色。CSW/1 下紧接的连续 DMC 规则属于自动说明区。手写备注请放在空行之后或标记之前。说明区与隐藏规则矛盾、隐藏字段重复时，程序会停止，`--use-gui-strands` 也不会跳过检查。
