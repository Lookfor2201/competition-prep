# 竞赛备赛智能助手 · competition-prep

面向职业院校竞赛指导教师的 Codex Skill。支持竞赛规程核对、教练排班与 Word 导出、学生建档、选手推荐、训练跟踪和可视化看板。

## 安装

将含有 SKILL.md 的目录命名为 competition-prep，复制到项目的 .agents/skills/ 下，在 Codex 中重新打开项目。运行脚本需要 Python 3.9 或更高版本。Word 导出需安装 python-docx。

## 使用

- 在 Codex 中输入“核对竞赛规程并生成报告”，附上竞赛材料。
- 输入“根据教练课表安排训练”，附上课表和训练任务。
- 输入“打开学生训练看板”，或在 Windows 双击打开学生看板.cmd。首次连接 WPS 需要 Git Bash 和有工作簿访问权限的账号。
- 入训建档与训练同步参见 [队员管理](references/students.md) 和 [训练记录](references/training.md)。定时任务由运行设备单独配置，指定一台设备负责写入。

## 数据与权限

本版本连接已配置的 WPS 问卷和工作簿，仅供授权团队使用。其他团队请先替换数据源及表单配置。训练和入训脚本的写入模式会修改共享工作簿。

## 测试

在 scripts 目录运行 `python -B -X utf8 -m unittest test_training test_sync_intake`。
