# Ink wash · 水墨预设

Use `--preset ink-wash` for ink on light paper. This built-in preset is implemented in [colors.py](../src/cross_stitch/colors.py). It removes light low-saturation areas including some white highlights. Check the output of `prepare` before stitching. Add intentional white knots explicitly. The [flower example](../examples/render) includes a palette and half-stitch regions.

浅纸水墨图可用 `--preset ink-wash`，算法在 [colors.py](../src/cross_stitch/colors.py) 中。浅色低饱和区域会被留白，也可能包含原本要保留的白色高光。先查看 `prepare` 导出的图，再单独添加白色结点。[花枝样例](../examples/render) 演示了指定色号和局部半针。
