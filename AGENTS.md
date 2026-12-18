# Engineering rules / 工程规范

Follow CONTRIBUTING.md and CONTRIBUTING.zh-CN.md. Test first, observe the expected failure, implement the smallest fix, refactor, then run docker/check before committing. Use literal test oracles and real file readers. Never commit personal artwork, local paths, credentials or generated outputs. Do not change the installed editor.

遵守中英文贡献指南。先运行测试观察预期失败，最小实现后再重构，提交前执行 docker/check。用独立期望值和真实文件读取器。不得提交私人作品、本机路径、凭据或生成物。保留原有编辑器安装。
