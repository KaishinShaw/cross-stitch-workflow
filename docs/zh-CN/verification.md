# 工程与验收

[English](../en/verification.md) · [使用教程](guide.md)

Python 负责像素处理，随后生成临时针法列表。Qt 原生助手直接编译 [KXStitch 3.0.0](https://github.com/KDE/kxstitch/tree/v3.0.0/src) 的部分源码，调用 Document::write 与 Document::readKXStitch。项目不保存完整编辑器副本。构建时准备固定版本的 DMC 色卡和符号文件，启动器校验哈希，并隔离 HOME 和 XDG 设置。助手属于内部接口。

KXS 是母版。原生色表保存普通针与回针股数。额外规则以 JSON 文本写入文档属性 csw.strands.v1，并在说明中保留 CSW/1 标记。导出读取最新 KXS。若原生默认值与明确规则冲突，程序报错。普通 KXS 缺少该属性时采用编辑器中的默认值。请保留自动生成的说明。

## 运行测试

```sh
docker/check
ctest --test-dir build -V
docker build -t csw-test:26.04 - < docker/Dockerfile
docker/verify
```

最后一条命令在宿主机校验上游归档，将已提交的项目文件传入全新的 Ubuntu 26.04 容器，并禁用容器网络。通过 `docker run --rm csw-test:26.04 cat /packages.tsv` 获取依赖版本。构建需要 C++20 编译器、CMake 3.24 或更高版本、Qt 6、KF6 和 Magick++。Dockerfile 提供参考包名。测试驱动使用系统 Python、Pillow、PyQt6、Little CMS 2 和 Poppler。CTest 运行 unittest，并用另一进程执行 Qt Test 读取器。

## 文件交换约定

[OXS](https://www.ursasoftware.com/OXSFormat/) 导出采用 [Embroiderly 0.8.0](https://github.com/embroidery-space/embroiderly/blob/v0.8.0/crates/embroiderly-parsers/src/oxs.rs) 的针法表示。色表下标 0 表示绣布。左上、右上、左下、右下四角按位记为 1、2、4、8。半针对应 6 或 9。3/4 针拆成半针和同色剩余一角。普通 1/4 针设置 petit 为 false。回针和结粒坐标除以二。比较时检查网格、布目、DMC 色号、各色所占角及重复次数、回针线段和结粒位置。工具只比较上述表示，可能拒绝其他 OXS 写法和迷你针。OXS 验收不包括符号、版式和股数规则。

## 复现发版验收

1. 运行[菱形精修样例](guide.md)。在原版编辑器中仅擦除左上角的全针，另存并重开。将 `inspect --json` 结果与原版对照，应剩 24 条底针，半针方向、回针、结点、符号和股数保持原样。
2. 按下方命令生成全组合样例及 OXS。在 [Embroiderly](https://docs.embroiderly.niusia.me/reference/pattern-formats) 中打开，另导为第二份 OXS，再重开该文件。执行核对命令。对虞美人样例重复上述步骤。使用公开素材或隔离的离线应用。
3. 用 100% 比例预览 A4 图纸，对照原网格检查符号表、接图、跨页回针和用线量。自动测试还会将 120 × 160 格案例渲染为两套各 11 页的图纸。线长沿用 KXStitch 的针法权重，回针按半格坐标的曼哈顿距离计算。分支和长距离走线会影响实耗。
4. 打标签前检查全部提交中的私人路径、素材及凭据。本机、干净容器和 CI 均须通过，完成两款软件的互操作检查、打印效果复查及独立本机作品的维护者验收。禁止上传私人验收文件。

```sh
python3 examples/masks.py
./cross-stitch create build/masks.png --exact-palette --fractionals --edits examples/masks.json --output build/masks.kxs
./cross-stitch export build/masks.kxs --oxs --out build/check-oxs
# 将再次导出的文件保存为 build/returned.oxs
./cross-stitch inspect build/masks.kxs --compare-oxs build/returned.oxs
```

首轮 Linux 实测使用原版 KXStitch 3.0.0 和隔离的离屏剪贴板。Embroiderly 0.8.0 在浏览器加载后断网运行。菱形样例仅改变目标针位，其余字段一致。16 × 2 格测试图与 80 × 104 格虞美人均通过 OXS 位置比较。每个候选版本需重新验证。
