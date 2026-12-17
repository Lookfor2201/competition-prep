# 竞赛备赛智能助手 · Competition Prep

[中文](#中文) · [English](#english)

## 中文

面向职业院校竞赛教练的 Codex Skill。教练可以从竞赛规程提取要求，结合课表编排训练，并在 WPS 共享工作簿中跟踪每名队员的技能变化。

| 功能 | 使用示例 |
| --- | --- |
| 规则核对 | 上传规程和评分表，提取截止日期、分值和材料清单，标注原文出处。 |
| 训练排班 | 上传多位教练的课表截图，按可用时段编排训练并导出 Word 周计划。 |
| 学生建档 | 同步入训问卷，登记多项技能，提取情境应对行为供教练复核。 |
| 选手推荐 | 按岗位要求和已核验的技能证据生成候选名单，列出缺测项。 |
| 训练跟踪 | 保留入训水平，以最近三次有效训练均分更新当前水平，统计各技能训练次数。 |
| 可视化看板 | 按赛项、梯队或队员筛选，查看技能变化和训练明细。 |

### 安装与使用

1. 解压发布包，将含有 `SKILL.md` 的目录放到项目的 `.agents/skills/competition-prep/` 下，重新打开 Codex 项目。
2. 安装 Python 3.9 或更高版本。使用 Word 排班导出时运行 `python -m pip install python-docx`。
3. 在 Codex 中输入“打开学生训练看板”。Windows 也可双击 `打开学生看板.cmd`。安装金山文档 CLI 需要 Git Bash，首次连接请用有工作簿权限的 WPS 账号授权。

### 数据与运行方式

此版本预设了团队的 WPS 问卷和工作簿。其他团队使用前请替换数据源及表单配置。打开看板只读取数据，建档和训练同步会写入共享工作簿。请指定一台设备配置定时任务。当前团队每 12 小时同步入训答卷，每天北京时间 22:00 刷新训练记录和技能水平。

情境应对建议分供教练复核。选拔使用已核验证据，最终名单由教练确认。详见[队员管理](references/students.md)、[训练记录](references/training.md)和[评分说明](references/response-review.md)。

## English

Competition Prep is a Codex skill for vocational education coaches. It extracts requirements from competition documents, schedules training around teaching commitments, and tracks individual progress in a shared WPS workbook.

| Feature | What you can do |
| --- | --- |
| Rules review | Extract deadlines, scoring criteria and required documents with references to the source material. |
| Scheduling | Upload coaches’ timetable screenshots and export a weekly training plan to Word. |
| Student intake | Import form responses, record multiple skills per student and flag descriptions of coping strategies for coach review. |
| Candidate matching | Shortlist candidates using role requirements and verified skill evidence. Identify missing assessments. |
| Progress tracking | Keep the intake baseline, average the latest three valid sessions and track attendance by skill. |
| Dashboard | Filter by event, training group or student to explore skill changes and individual training records. |

### Installation and use

1. Extract the release archive. Place the folder containing `SKILL.md` at `.agents/skills/competition-prep/` in your project and reopen it in Codex.
2. Install Python 3.9 or later. For Word export, run `python -m pip install python-docx`.
3. Ask Codex to “Open the student training dashboard.” On Windows, you can also double-click `打开学生看板.cmd`. Installing the WPS CLI requires Git Bash. Authorize a WPS account with workbook access on first use.

### Data and operations

This release connects to the team's configured WPS forms and workbook. Other teams should replace the data sources and form settings before use. The dashboard reads the workbook. Intake and training synchronization write to it. Configure scheduled jobs on one device. The current team imports intake responses every 12 hours and refreshes training records and skill levels daily at 22:00 China Standard Time (UTC+8).

Coaches review AI suggestions about reported behavior and make final selection decisions using verified evidence. See the Chinese guides for [student management](references/students.md), [training records](references/training.md) and [assessment](references/response-review.md).

## 测试 · Tests

在仓库根目录执行以下命令。Run these commands from the repository root.

```sh
cd scripts
python -B -X utf8 -m unittest test_training test_sync_intake
```
