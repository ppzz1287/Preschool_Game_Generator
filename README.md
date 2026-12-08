# 拾阶 · 幼儿园教师游戏生成器

拾阶面向幼儿园教师，将自然语言描述的教学需求转化为游戏方案和可试玩的网页游戏。教师输入需求、选择年龄，系统检索课程与教材知识，设计教学目标和关卡；教师核看并确认方案后，系统制作游戏，执行操作检查与教学规则核对，最后提供试玩入口。

## 主要功能

- **教学需求理解**：支持3—4岁、4—5岁、5—6岁，根据教学目标规划关卡。
- **知识检索**：结合课程候选、教学规则、机制映射和教材OCR内容，为方案提供可查看的教学依据。
- **方案确认**：查看教学目标、关卡玩法和资料摘录，核看后确认制作。
- **游戏制作与检查**：生成网页游戏，执行实际操作、完成条件和规则一致性检查，展示制作进度。
- **游戏管理**：在“我的制作”中查看需求、制作状态、结果和后续版本。
- **历史精选**：内置10款可试玩案例，包括小芽岛冒险、小手洗洗乐、交通、分类与排序等主题。

## 环境准备

当前安装脚本面向Windows，推荐使用以下环境：

| 工具 | 用途 |
|---|---|
| Git | 获取和更新项目 |
| Python 3.13及py启动器 | 运行服务、检索与生成流程 |
| Node.js 24 | 运行浏览器操作检查 |
| Codex CLI | 执行模型生成、修订和截图评审 |
| Playwright Chromium | 自动试玩和截图，由安装脚本下载 |
| Blender（可选） | 制作三维游戏资产 |

按[Codex CLI官方说明](https://learn.chatgpt.com/docs/codex/cli)完成安装和账号认证，并确认账号具有可用模型权限。模型调用期间保持网络连接。

## 安装与启动

### 1. 获取项目

在终端执行以下命令获取项目：

```powershell
git clone https://github.com/Sange512/Preschool_Game_Generator.git
cd Preschool_Game_Generator
```

### 2. 安装依赖

在项目根目录运行：

```powershell
./setup.ps1
```

脚本依次创建Python虚拟环境、安装锁定的Python依赖、安装Node依赖、下载浏览器并执行环境检查。

- `requirements.txt`：Python核心直接依赖。
- `requirements.lock.txt`：经本地安装验证的完整Python依赖版本。
- `package-lock.json`：Node依赖版本。

也可以按步骤手动安装：

```powershell
py -3.13 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.lock.txt
npm ci
npx playwright install chromium
```

### 3. 启动生成器

```powershell
./start.ps1
```

浏览器访问：<http://127.0.0.1:8772/teacher>。

如8772端口已占用，可指定其他端口：

```powershell
./start.ps1 -Port 8872
```

对应地址为 <http://127.0.0.1:8872/teacher>。在启动终端按Ctrl+C停止服务。

## 制作游戏

### 试玩「小手洗洗乐 · 语音版」

首次安装依赖时可运行 `./setup.ps1 -UiOnly`。启动服务后，在「我的游戏 → 历史精选」打开「小手洗洗乐 · 语音版」，也可以直接访问 <http://127.0.0.1:8772/library/handwashing-voice/index.html>。如果使用了 `-Port`，请把链接里的端口改为实际启动端口。

随项目提供的 MP3 会直接在浏览器播放。试玩内置游戏无需腾讯云密钥或 Codex CLI。重新打开电脑后，从项目目录运行 `./start.ps1` 即可。

1. 打开“制作游戏”，用日常语言描述希望幼儿学习的内容。例如：“让孩子辨认圆形和正方形，把积木放到相应的轮廓中，放错后可以重新尝试。”
2. 选择班级年龄，点击“生成教学方案”。页面显示资料检索、目标理解、关卡设计和校验进度。
3. 核看教学目标、教学依据、关卡数量与玩法。需要调整时修改需求，重新生成方案。
4. 确认方案后点击制作，等待游戏生成与检查。制作期间可以查看进度，刷新页面后继续查看已保存任务。
5. 游戏准备好后打开试玩，由教师结合班级情况核看教学内容与操作。

首次使用建议选择一个明确、范围较小的教学目标，完整体验方案确认和试玩流程。

## 我的游戏

“我的游戏”提供三个分类：

| 分类 | 内容 |
|---|---|
| 全部游戏 | 历史精选及本地制作记录 |
| 历史精选 | 内置的10款游戏，点击“打开试玩”体验 |
| 我的制作 | 当前电脑上的制作任务、进度、游戏结果和后续版本 |

新安装时“我的制作”为空。开始制作后，任务自动保存在项目的`runtime`目录。历史精选保存在`static/library`，可在本地直接试玩。每款精选的玩法和来源说明可在卡片中展开查看。

## 教材检索

项目自带约22.7MB、2832页OCR内容的教材数据库。检索结果提供教材来源、年龄、学期、PDF页码和文字摘录，方便教师核看。

安装Python3后，在项目根目录即可单独检索教材：

```powershell
python scripts/search_textbooks.py "交通规则" --age 4-5 --limit 3
python scripts/search_textbooks.py "洗手" --limit 5
python scripts/search_textbooks.py "粗细" --age 4-5 --json
```

| 参数 | 说明 |
|---|---|
| `--age` | 按3-4、4-5或5-6岁筛选 |
| `--limit` | 返回条数，范围1—50，默认5 |
| `--term` | 按“上”或“下”学期筛选 |
| `--json` | 输出结构化JSON |

此检索命令使用Python标准库和本地SQLite全文索引，支持离线运行。OCR摘录用于辅助查阅，使用前请核看内容。向量检索的配置和教材更新方式见[教材说明](docs/TEXTBOOKS.md)及[依赖说明](docs/DEPENDENCIES.md)。

## 本地配置

可以在项目根目录创建`local-config.ps1`，供启动脚本加载个人运行配置。例如指定可用模型：

```powershell
$env:SHIJIE_CODEX_MODEL='你的可用模型名称'
```

常用配置项：

| 环境变量 | 用途 |
|---|---|
| `SHIJIE_CODEX_MODEL` | 指定Codex模型；默认采用CLI模型配置 |
| `SHIJIE_NODE` | 指定Node可执行文件 |
| `SHIJIE_NODE_MODULES` | 指定Node依赖目录 |
| `SHIJIE_BROWSER_CHANNEL` | 指定浏览器通道，例如chrome |
| `SHIJIE_BLENDER_EXE` | 指定Blender可执行文件 |
| `SHIJIE_VECTOR_MODEL` | 指定可选ONNX模型目录 |
| `SHIJIE_VECTOR_PYTHON` | 指定可选向量检索Python环境 |

其他文本模型配置见[依赖说明](docs/DEPENDENCIES.md)。完整生成流程中的模型能力要求以该说明为准。

## 环境检查与问题排查

```powershell
.venv/Scripts/python.exe scripts/doctor.py
```

环境检查显示Python依赖、浏览器、Codex CLI、知识数据和教材数据库状态：`PASS`表示检查通过，`FAIL`表示需要处理，`WARN`提示可选资源或待确认事项。账号认证、额度和真实模型响应需要通过实际生成进一步确认。

常用检查命令：

```powershell
.venv/Scripts/python.exe scripts/smoke.py
.venv/Scripts/python.exe scripts/smoke.py --browser
.venv/Scripts/python.exe scripts/smoke.py --library
```

遇到问题时，可先按以下方式处理：

- **模型服务或额度提示**：检查Codex认证、可用模型权限、额度及网络，再按页面提示重试。
- **浏览器组件缺失**：执行`npx playwright install chromium`。
- **端口被占用**：使用`./start.ps1 -Port 8872`。
- **教材数据库校验失败**：从仓库恢复`data/textbooks/textbook.sqlite`及对应的`manifest.json`，重启服务。
- **制作尚未通过检查**：在“我的制作”查看已保存的状态和原因，按页面提供的入口继续处理。

## 开发参考

- [依赖与运行配置](docs/DEPENDENCIES.md)
- [教材检索与资源更新](docs/TEXTBOOKS.md)
- [历史精选](docs/CLASSICS.md)
- [协作分工](docs/COLLABORATION.md)
- [验证记录](docs/VALIDATION.md)
