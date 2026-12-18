# Cross Stitch Workflow 0.2.1

Linux x86-64 · Source release · [English guide](docs/en/guide.md) · [中文教程](docs/zh-CN/guide.md)

## English

* An incomplete PDF stops the whole export. Failed PNG preparation preserves existing files. Successful CLI writes still replace the requested destination. Each demo now prints its own new directory.
* Match DMC IDs and RGB against the pinned chart. Stop on contradictory strand notes, duplicate JSON keys, ambiguous blends and unsupported OXS representations. GUI overrides preserve personal notes.
* Apply the alpha threshold before and after resizing. Reject high-depth PNG and TIFF inputs requiring conversion, empty cleanup results and manual half replacements over originally mixed cells.
* Look up same-thread overlaps in the appended backstitch table. The original charts keep their page numbers. The margin bars mark shared cells.
* Verify an extracted release without Git metadata using the same container as CI. Checkout runs on Node 24. Tests cover digital rendering and interchange with KXStitch 3.0.0 and Embroiderly 0.8.0. Physical printing and sample stitching remain unverified.

## 中文

* PDF 写入失败时取消整批交付。PNG 预处理失败时保留原文件。CLI 成功时仍按指定路径写入。每次运行示例都会新建目录并打印路径。
* 核对 DMC 色号和 RGB。遇到股数说明矛盾、JSON 重复字段、混线及不支持的 OXS 写法时明确报错。采用编辑器股数时保留手写备注。
* 缩放前后检查透明度。需要转换的 16 位 PNG 和 TIFF、清理后的空图、在原始混色格指定半针均会停止。
* 同色回针重合时追加起终点明细，保留原图页码。页边短条标出重复区域。
* 解压发行包后可直接运行容器验证，无需 Git 元数据。检出步骤使用 Node 24。数字验收覆盖图纸、KXStitch 3.0.0 与 Embroiderly 0.8.0。尚未进行实物试印或试绣。

# Cross Stitch Workflow 0.2.0

Linux x86-64 · Source release · [English guide](docs/en/guide.md) · [中文教程](docs/zh-CN/guide.md)

## English

* Restore integer counts for reversible metric densities. Resolve explicit palette conflicts with `--use-gui-strands` after checking the warning. Original masters remain unchanged.
* Compare physical OXS stitch types, sections, colors and indices. A former match based on corner coverage alone can now fail. Three-quarter stitches retain the documented half-plus-quarter encoding.
* Find separate base, outline, knot and exception sheets in the new layer PDFs. Affected main tiles point to their pages. The estimates count physical stitches once.
* Build from source with `docker/check`. Version queries work without the Python Little CMS binding. Color selection is unchanged.
* Digital verification uses KXStitch 3.0.0, Embroiderly 0.8.0 and rendered A4 charts. Physical printing and sample stitching have not been verified. Check the 20 mm bar before printing a full set.

## 中文

* 按可逆条件还原公制工程的整数布目。股数冲突时可核对提示，再用 `--use-gui-strands` 显式采用调色板中的普通针和回针股数。母版保持原样。
* OXS 现在会核对针法类型、章节、颜色与索引。旧版仅凭占角相同而通过的文件可能被拒绝。三分之四针仍按半针加一角交换。
* 分层附件提供底针、分色回针、法式结及特殊针法明细。相关主图分图标明附件页码。采购用量只计一次。
* 使用 `docker/check` 从源码构建。查询版本无需加载 Python 侧的 Little CMS 绑定。沿用原有配色行为。
* 数字验收使用 KXStitch 3.0.0、Embroiderly 0.8.0 和 A4 转图检查。尚未实物试印或试绣，批量打印前请核对 20 毫米标尺。

# Cross Stitch Workflow 0.1.0

Linux x86-64 · Source release · [English guide](docs/en/guide.md) · [中文教程](docs/zh-CN/guide.md)

## English

* Create editable KXS patterns from exact pixels, selected DMC colors or automatic palettes. Enable partial stitches, paper removal and coordinate edits as needed.
* Export color or monochrome A4 charts, a stitch preview, thread estimates and OXS. Check reader compatibility with `inspect --compare-oxs`.
* Try the CC0 diamond, four-corner test pattern and red poppies. The source build pins KXStitch 3.0.0. After setup, image processing and chart generation work offline.
* Tested with KXStitch 3.0.0 and Embroiderly 0.8.0. Preserve KXS and thread lists for strand rules. OXS exchange covers stitch placement in the documented profile. Use trusted inputs.

## 中文

* 从原色像素图、指定线号或自动配色生成可编辑 KXS。按需启用分数针、浅纸去底和坐标精修。
* 导出彩色与黑白 A4 图纸、绣迹预览、估算线表和 OXS。可用 `inspect --compare-oxs` 检查针位。
* 随附 CC0 菱形、四角针法组合及虞美人图样。源码构建固定使用 KXStitch 3.0.0，完成依赖准备后可离线制图。
* 已实测 KXStitch 3.0.0 和 Embroiderly 0.8.0。请保留 KXS 和线表以核对股数。OXS 验收覆盖文档中约定的针位表示。请使用可信的输入文件。
