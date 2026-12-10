# 第14章 地理信息系统（GIS）与空间叙事 · 配套资源

《数智人文方法与实践》（上海交通大学出版社，拟出版）第14章配套材料。面向文科本科生：不需要编程基础，用 **StoryMap** 和 **提示词工程＋大模型（DeepSeek 等）** 完成一件可核查的数字文化地图作品。

## 快速开始（约 90 分钟）

1. 打开 `data/zhenghe_storymap_dataset.xlsx`，浏览“事件场景”和“StoryMapJS幻灯片”两张表。
2. **路径A（无代码）**：按 `guides/StoryMapJS_郑和下西洋_分步操作说明.docx` 在 StoryMapJS 中制作故事地图；可先看演示视频 `guides/StoryMapJS_郑和下西洋_分步演示.mp4`。
3. **路径B（提示词＋大模型）**：按 `prompts/prompt_cards.md` 的 P1—P6，让 DeepSeek 等模型帮你抽取地名、补坐标候选、建议情感编码、生成 StoryMap 数据和单文件动态情感地图；每一步都人工核验。
4. 用 `templates/leaflet_emotion_map.html` 对照检查模型生成的网页（双击即可打开，需联网）。
5. 提交：作品链接或 HTML 文件＋数据表＋人智协同日志。

## 文件夹

| 路径 | 内容 |
|---|---|
| `data/` | 郑和七下西洋教学数据集：Excel（7 次航行、30 个场景、19 个地点、13 位人物、16 项图片链接、编码规则）、CSV、GeoJSON、StoryMapJS JSON |
| `prompts/` | 提示词卡 P1—P6 与人智协同日志模板 |
| `templates/` | 参考实现：`leaflet_emotion_map.html`（动态情感地图）、`storymapjs_preview.html`（StoryMapJS 成品预览） |
| `guides/` | StoryMapJS 分步操作说明（Word）与演示视频 |
| `web/` | 第14章互动教学网页（离线版，打开 `web/index.html`） |
| `advanced/` | 进阶与参考：QGIS、历史地图配准、地名辞典、长征与徐霞客案例、多智能体等，供学有余力的同学练习 |

## 数据说明

- 坐标为今天可对应的城市或遗址位置（WGS 84），不是船队停泊的精确位置；连线为示意航线。
- 情感是对史料叙述语气的教学编码，不代表历史人物的真实心理。
- 宝船尺度、第二次下西洋郑和是否亲行、郑和卒年等争议点在“可信度”列标为“较可能／待考”。
- 图片均为 Wikimedia Commons 链接，许可“待核”，使用前请打开页面确认许可与署名。
- 数据由 AI 辅助整理，正式使用前请与校点本及权威研究核对。

## 许可

教材正文版权归作者与出版社。数据与代码的开放许可由作者确定后在此注明（建议：数据 CC BY 4.0，代码 MIT）。
