# 仓库自带教材检索

`data/textbooks/textbook.sqlite`随代码一起提供，约22.7MB，包含2832页OCR文字、教材/年龄/页码信息和全文索引。不需要原始PDF，也不需要API、Codex、第三方Python包或向量模型即可检索。

电脑安装Python3后，在仓库根目录：

```powershell
python scripts/search_textbooks.py "交通规则" --age 4-5 --limit 3
python scripts/search_textbooks.py "洗手" --limit 5
python scripts/search_textbooks.py "粗细" --age 4-5 --json
```

结果包含教材来源、年龄、学期、PDF页码和OCR摘录。网络断开后仍可使用。无需先执行setup.ps1。

## 检索范围

| 资源 | 能力 |
|---|---|
| 克隆仓库自带的知识数据和SQLite | 课程规则及教材OCR内容的词法检索 |
| 另配ONNX模型并重建向量索引 | 增加当前实现的向量检索融合路径 |
| 原教材PDF | 供人工核看OCR与页面；不是检索运行的必需文件 |

词法检索覆盖随包教材数据库的全部页面，不等于包含所有幼儿教材，也不等于已开启向量检索。OCR内容及教学适用性仍需核看。

## 更新与恢复

manifest.json记录随包数据库的大小、SHA256及OCR页数，doctor.py检查其完整性。只有基线数据库获准提交Git，其余SQLite仍被忽略。数据库更新应与manifest一起提交；启用向量检索时另行重建索引。

若数据库损坏，可重新获取仓库中的文件；也可使用scripts/install_textbooks.py从匹配manifest的备份恢复。安装或替换后重启生成器。

数据库含教材文字，建议协作仓库设为私有并限定参与者。原PDF和个人文档均未加入。

## 自有教材

当前没有任意PDF的上传、OCR和导入界面。把PDF放进data目录不会自动加入检索。新增教材需另外完成文字提取/OCR、年龄和来源标注、索引构建及内容核对，再接入本项目的数据结构。
