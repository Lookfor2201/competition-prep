# 竞赛选手管理与训练助手 · Competition Team Manager

[中文](#中文) · [English](#english)

## 中文

帮助职业院校教练建立选手库、推荐参赛人选、跟踪训练进展，并通过 WPS 同步数据。也可核对竞赛规程，结合教练课表编排训练。

### 一、选手管理

#### 1.1 入训与评估

- [1.1.1 学生入训建档与选手库管理](SKILL.md#111-学生入训建档与选手库管理)
- [1.1.2 AI 情境应对与心理素质辅助评估](SKILL.md#112-ai-情境应对与心理素质辅助评估)

#### 1.2 选拔与培养

- [1.2.1 智能选手推荐](SKILL.md#121-智能选手推荐)
- [1.2.2 训练工单与动态技能评价](SKILL.md#122-训练工单与动态技能评价)

#### 1.3 数据分析与管理

- [1.3.1 学生训练可视化看板](SKILL.md#131-学生训练可视化看板)
- [1.3.2 WPS 云端同步与自动化管理](SKILL.md#132-wps-云端同步与自动化管理)

### 二、辅助功能

- [2.1 竞赛规则智能核对](references/rules.md)
- [2.2 多教练智能训练排班与 Word 周计划导出](references/input.md)

### v1.1.0 升级与配置

原调用名为 `$competition-prep`，新版使用 `$competition-team-manager`。先备份旧版配置，安装后将已有定时任务指向新目录，避免两套任务同时写入。训练图片预览需要 `python -m pip install Pillow`。图片题可选，WPS 要求填写者登录。缩略图不可用时可跳转至答卷汇总表。

在本地安装目录全文替换以下占位符，勿将配置后的文件提交到公开仓库。先按 references 中的说明准备同结构的表单和工作簿。

- `TEAM_BOOK` 为工作簿链接末段，`INTAKE_SHEET` 和 `TRAINING_SHEET` 为两份答卷汇总表链接末段。
- `INTAKE_SID`、`TRAINING_SID` 为填写链接末段，`INTAKE_FORM_ID`、`TRAINING_FORM_ID` 为管理页的表单编号。
- `DRIVE_ID` 与 `FOLDER_ID` 仅供入训汇总表自动查找使用。默认使用指定汇总表。
- 打开页面只读。点击“刷新数据”会同步问卷并写入工作簿。定时任务需另行配置。

### 安装与使用

1. 解压发布包，将含有 `SKILL.md` 的目录放到项目的 `.agents/skills/competition-team-manager/` 下，重新打开 Codex 项目。
2. 安装 Python 3.9 或更高版本。使用 Word 排班导出时运行 `python -m pip install python-docx`。
3. 在 Codex 中输入“打开学生训练看板”。Windows 也可双击 `打开学生看板.cmd`。安装金山文档 CLI 需要 Git Bash，首次连接请用有工作簿权限的 WPS 账号授权。

### 数据与运行方式

公开版使用占位符。先在本地副本中按下方说明配置 WPS。打开看板只读取数据，建档和训练同步会写入共享工作簿。请指定一台设备配置定时任务。建议每 12 小时同步入训答卷，每天北京时间 22:00 刷新训练记录和技能水平。

情境应对建议分供教练复核。选拔使用已核验证据，最终名单由教练确认。详见[队员管理](references/students.md)、[训练记录](references/training.md)和[评分说明](references/response-review.md)。

## English

Competition Team Manager helps vocational coaches manage student profiles, shortlist candidates, track training progress and sync records with WPS. It also reviews competition rules and schedules training around teaching commitments.

### 1. Competitor management

#### 1.1 Intake and assessment

- [1.1.1 Student intake and profiles](SKILL.md#111-学生入训建档与选手库管理)
- [1.1.2 AI-assisted review of responses to challenges](SKILL.md#112-ai-情境应对与心理素质辅助评估)

#### 1.2 Selection and training

- [1.2.1 Candidate matching](SKILL.md#121-智能选手推荐)
- [1.2.2 Training tasks and skill assessment](SKILL.md#122-训练工单与动态技能评价)

#### 1.3 Analytics and data management

- [1.3.1 Student training dashboard](SKILL.md#131-学生训练可视化看板)
- [1.3.2 WPS synchronization and automation](SKILL.md#132-wps-云端同步与自动化管理)

### 2. Support tools

- [2.1 Competition rules review](references/rules.md)
- [2.2 Multi-coach scheduling and Word export](references/input.md)

### Upgrading to v1.1.0

Back up local settings and switch from `$competition-prep` to `$competition-team-manager`. Repoint scheduled jobs to the new folder. Install Pillow for optional image previews. WPS requires sign-in for forms with an image question. The refresh button writes to WPS.

In a private copy, replace TEAM_BOOK, INTAKE_SHEET and TRAINING_SHEET with the final URL segments of the workbook and response sheets. Replace INTAKE_SID and TRAINING_SID with the public form codes and INTAKE_FORM_ID and TRAINING_FORM_ID with the management IDs. DRIVE_ID and FOLDER_ID are used only for optional folder discovery. Match the schemas described in references. Do not commit local settings.

### Installation and use

1. Extract the release archive. Place the folder containing `SKILL.md` at `.agents/skills/competition-team-manager/` in your project and reopen it in Codex.
2. Install Python 3.9 or later. For Word export, run `python -m pip install python-docx`.
3. Ask Codex to “Open the student training dashboard.” On Windows, you can also double-click `打开学生看板.cmd`. Installing the WPS CLI requires Git Bash. Authorize a WPS account with workbook access on first use.

### Data and operations

Configure your own WPS sources locally before use. The dashboard reads the workbook. Intake and training synchronization write to it. Configure scheduled jobs on one device. Suggested schedule: import intake responses every 12 hours and refresh training records and skill levels daily at 22:00 China Standard Time (UTC+8).

Coaches review AI suggestions about reported behavior and make final selection decisions using verified evidence. See the Chinese guides for [student management](references/students.md), [training records](references/training.md) and [assessment](references/response-review.md).

## 测试 · Tests

在仓库根目录执行以下命令。Run these commands from the repository root.

```sh
cd scripts
python -B -X utf8 -m unittest test_training test_sync_intake
```
