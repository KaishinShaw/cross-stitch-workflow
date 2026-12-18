# Cross Stitch Workflow

[English](README.md) · Linux x86-64 · v0.2.1

[完整使用教程](docs/zh-CN/guide.md) · [格式与验收](docs/zh-CN/verification.md) · [公开图样生成器](examples/poppies.py)

这个独立项目用 KXStitch 3.0.0 源码构建配套程序，在本机离线生成可编辑的手工十字绣工程。项目由社区维护，与 KDE 无隶属关系。先用小菱形检查 DMC 原色导入和 KXS 读写。

[精修指南](docs/zh-CN/guide.md#读取编辑器保存的工程)介绍公制布目还原、GUI 股数冲突处理、严格针法核对和分层打印。遇到回针或法式结遮挡时，可单独打印底针页。

## 从源码运行

按 [docker/Dockerfile](docker/Dockerfile) 安装列出的依赖，使用系统 Python。此源码版还需要构建原生助手并准备资源。在仓库根目录运行以下命令。

```sh
docker/check
./cross-stitch create examples/tiny.ppm --exact-palette --output build/sample.kxs
./cross-stitch inspect build/sample.kxs --json
```

首次构建会获取并核对固定的上游源码。用 KXStitch 3.0.0 打开生成的工程。保真模式保留原像素，包括不透明的白色。全透明像素留白。请使用可信的本地文件。

## 干净构建

```sh
docker build -t csw-test:26.04 - < docker/Dockerfile
docker/verify
```

容器在 /packages.tsv 中记录实际安装的软件包版本。Ubuntu 镜像会更新安全补丁，因此以输出行为一致作为复现标准。

[贡献指南](CONTRIBUTING.zh-CN.md) · [外部依赖](THIRD_PARTY.md) · [代码许可](LICENSE) · [样例许可](LICENSES/CC0-1.0.txt)

上述容器命令也适用于解压后的正式源码包，无需 .git 目录。在 Git 仓库里它验证 HEAD。在解压目录里它只传递 `docker/source-files` 的清单内容。保存已验证的上游源码归档和容器镜像后，可用 `CSW_KXS_ARCHIVE` 指向该归档离线复验。
