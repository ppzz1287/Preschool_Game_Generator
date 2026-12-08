# 运行依赖

| 依赖 | 用途 | 交接方式 |
|---|---|---|
| Python3.13及requirements.txt | 服务、协议、生成与检查 | 各自创建虚拟环境 |
| Node.js与Playwright | 实际鼠标操作和截图检查 | npm ci及安装Chromium |
| Codex CLI | 方案、代码生成、修订与截图评审 | 各自安装和认证；无Codex者做页面/样例开发，由负责人验收真实生成 |
| Phaser3.90.0 | 二维运行 | 已包含代码、版本和哈希 |
| Three.js | 三维运行 | 已包含运行库和原许可证 |
| Blender | 三维程序建模 | 开发三维时另装，二维无需安装 |
| 教材OCR数据库 | 教材活动细节检索 | 随Git提供data/textbooks/textbook.sqlite，无需原PDF |
| ONNX模型 | 可选向量检索 | 另行交接模型和tokenizer，不上传Git |

当前二维流程是程序绘制，不依赖ComfyUI、图片生成模型或旧游戏项目。

589条运行知识记录保留课程、约束、机制映射和规则。整理时排除了文档笔记、项目案例参考等161条记录，因此与原电脑完整检索语料不完全相同；不能把精简包的检索结果称为原配置严格复现。原有候选/未审校状态保留。

可选向量检索：安装requirements-vector.txt，把原配套模型放入 `local-models/bge-small-zh-v1.5-onnx`（model_quantized.onnx、tokenizer.json等），设置SHIJIE_VECTOR_PYTHON和SHIJIE_VECTOR_MODEL。进入src目录，用对应Python执行 `-m teacher_studio.vector_worker build`。编码配置在vector_encoder.py，搬家或资料变化后需要重建索引。没有索引时明确回退词法检索。

requirements.txt记录核心直接依赖，requirements.lock.txt锁定本次新建Windows Python3.13环境实际安装并验证的全部Python包。Node依赖通过package-lock.json锁定。普通Python不需要安装bpy/mathutils，它们由Blender提供。

首次安装可直接使用根目录setup.ps1。以后用scripts/doctor.py检查依赖和数据。教材数据库已随Git提供，无需额外交接或上传原PDF。仅检索时运行scripts/search_textbooks.py，只需要Python标准库，详见TEXTBOOKS.md。
