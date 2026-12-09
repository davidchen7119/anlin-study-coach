# 安琳学习顾问（anlin-study-coach）

面向家长的多年期学习档案与作业复核 Skill（当前服务于小学六年级数学/英语，架构原生支持**升入初中后的跨学段、全学科扩展与多年海量图片留存迁移**）。

## 核心规则与能力

1. **一次读取、永久留存、绝不重复读旧图（适合多年海量图片与换机迁移）**：
   - 照片目录兼容 `科目/YYYYMMDD/图片` 与多年分层 `科目/YYYY/YYYYMMDD/图片`；
   - `archive.py scan` 采用 **Stat 快速缓存 + SHA-256 双层指纹**，未变动的老照片毫秒级跳过，只有新增/变更文件才算哈希；读过入库的照片状态锁为 `reviewed`（模糊旧图可通过 `close-followup` 关闭），大模型**永不重复识图**；
   - 已读取内容永久按年份分桶留存在纯文本 `.study/records/<YYYY>/<batch-id>.json` 中（全程相对路径，换电脑/硬盘/NAS 直接整目录拷贝即用），SQLite 缓存随时可 `rebuild`；
   - 历史分析通过本机 `archive.py summary --json` 秒级聚合紧凑 JSON，几年积累上千道题也不撑爆上下文；
   - 多年后可将早期原图移至冷备份盘并在 `.study/profile.json` 标记 `cold_archived_years`，历史记录完整保留且不报失联告警。
2. **检查前先确认科目（动态适配全学科）**：只读扫描待查队列，动态列出有新增照片的科目，询问家长本次检查哪一科还是全部科目。
3. **独立复核 + 空白题统一判错/不会做**：初答、老师批注、订正三字段分离；所有答题区真正空白的题目（老师明确划掉/免做除外）统一判定为 `verdict: "incorrect"`、`answer_status: "not_answered"`、`error_types: ["未作答/不会做"]`。
4. **三件套输出前先询问 + 一次性输出到可见文件夹 `学习报告与组卷/`**：
   - 新图批改留存入库（`ingest --no-report`）后，先给简明批改小结，再询问家长是否需要**一次性输出三件套**（HTML 多维看板 + 文字学习报告 +《组卷指导意见》）、仅输出看板+报告、还是本次仅留存；
   - 家长确认后，所有要看的文件直接输出到作业根目录的非隐藏文件夹 **`学习报告与组卷/`**（Mac 访达 / Windows 资源管理器直接可见可双击），同时在 `.study/` 保留归档镜像。
5. **疑问错题核对 + 多维组卷方向 + L1–L4 难度表（严禁出题）**：
   - 若选择输出《组卷指导意见》，严格完成必问环节：错题清单**只列疑问项**，**强制完整展示针对当前学段与学科族的 L1–L4 难度对照表**、6 大组卷方向、4 套体感难度套餐与题量/分卷；
   - **强制红线：严禁出题**，最终交付物严格止步于零题目正文的《组卷指导意见》。

## 目录结构

```text
anlin-study-coach/
├── SKILL.md                                   # 技能主规则与完整工作流（Step 1–4）
├── README.md                                  # 本说明文件
├── agents/
│   └── openai.yaml                            # 技能界面摘要与默认触发提示
├── references/
│   ├── archive-workflow.md                    # 增量扫描、summary 聚合与冷归档操作规范
│   ├── record-schema.md                       # Schema v1 批改记录字段与统计口径
│   ├── learning-dashboard-template.md         # HTML 多维看板页面与图表固定规范
│   └── practice-composition-brief.md          # 组卷方向、L1–L4 难度标尺与组卷指导模板
└── scripts/
    ├── archive.py                             # 零第三方依赖本地索引、校验、聚合与报告脚本
    └── tests_archive.py                       # 单元测试（21 项全覆盖）
```

## 产物位置一览

**家长直接查看的可见目录（非隐藏，位于作业根目录）：**
| 产物 | 路径 |
|---|---|
| 可视化多维学习看板（HTML） | `学习报告与组卷/dashboard-<YYYYMMDD>.html` |
| 文字版学习档案报告 | `学习报告与组卷/learning-report.md` |
| 组卷指导意见（仅方案，含 L1–L4 难度表，零具体题目） | `学习报告与组卷/brief-<YYYYMMDD>-<subject>.md` |

**长期留存底座（位于 `.study/`，纯文本相对路径，可跨机直接迁移）：**
| 产物 | 路径 |
|---|---|
| 按年分桶的不可变批改记录（JSON） | `.study/records/<YYYY>/<batch-id>.json` |
| 图片指纹与增量状态缓存 | `.study/manifest.json` |
| 本地查询数据库（可 `rebuild` 重建） | `.study/learning.db` |
| 学段、科目、难度校准与冷归档年份配置 | `.study/profile.json` |
| 已关闭模糊图核对日志 | `.study/followup_resolutions.json` |
| 报告/看板与组卷内部镜像 | `.study/reports/` 与 `.study/practice/` |

## 快速验证脚本

```bash
python3 scripts/tests_archive.py
```
