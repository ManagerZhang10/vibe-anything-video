---
name: vibe-video-pipeline
description: 把一篇论文、一个原理、一段历史、一份财报或一本书的观点，做成 1–10 分钟、带配音和字幕的竖屏知识讲解动效视频（HyperFrames 渲染 HTML 成 mp4）。按 7 道工序走：选题判断、审稿定主线、分镜、多个子 agent 扮不同观众试映、开头动效、整片动效预览、配音渲染配乐出片（另一个模型只看成片答题验收），每道交一个页面、人点头再往下。AI、科技、历史、财经、心理等知识题材都适用。触发词：「把这篇做成视频」「做个讲解视频」「出一条竖屏视频」「改一下那条视频的某一段」「试映一下稿子」「配音」「配乐出片」「验收这条片子」「出封面」「写标题文案」。不适用：真人口播的剪辑、横屏长课程、PPT / 幻灯片 deck、只要文字解读、实拍素材剪辑、广告宣传片。
---

# 讲解视频

做出来的片子好不好，只用下面四条判断。它们是验收的眼光，不是做法：怎么讲、怎么画由做的人自己定。

<!-- PRINCIPLES:BEGIN -->
终极指标只有两个：播放量和涨粉。驱动观众看下去的是好奇心，我们要提供的是有价值的信息。

短视频平台偏快速消费：10 分钟以内，观众要毫无压力地跟上讲解，看完带走知识和结论。

**观众画像**：每期在 BRIEF.md 写一句、在 series.json 的 `viewer_persona` 配一句（试映的子 agent 也读它）。默认是：对这个领域好奇、受过良好教育、听得懂日常叙事，但不熟悉这个细分方向的术语。例如 AI 题材可以写成「了解 AI、关注 AI 落地的人，听得懂技术叙事，但不熟悉这个细分方向的术语」。

1. **开头锋利**：5 秒内把要讲的问题摆明，第一个画面、第一句话就把全片最重要的那条问题讲清楚摆出来。
2. **大白话**：再复杂的东西都有简单朴素的理解。术语能不用就不用；非用不可的，第一次出现就用一句大白话说清它是干什么的。核心是不需要专业背景也能听懂的朴素道理，技术实现只是外衣。
3. **一图胜千言**：抽象概念要多用视觉化表达：用图形、形状、位置排布和示意流程把意思演出来，大幅减少要读的文字，而不是堆名词、数字和文字说明。
4. **故事性**：讲成一个故事，观众不用回看就能跟上——像看电影一样线性看下去，不像读论文那样要拉进度条回去找前面的定义。
<!-- PRINCIPLES:END -->

检查工具、BRIEF、交接文件只原文引用这四条，不另写判断标准。对某条片子的意见只改那一条，记在项目的 `REVIEW.md`。

## 在哪做

主线、稿子、画面、配音、出片都在**同一个带上下文的会话**里做。要紧的不是上下文完全干净，而是别压着一堆复杂的偏好：做画面时只给简洁的 BRIEF（主线、每幕要让观众看懂什么、规格），然后放手做。`references/06-checklist.md` 只在做完之后验收时读，不要塞进生成阶段。

## 7 道工序

越便宜的步骤越往前放（改稿 < 改画面 < 重新配音）。每道工序交一个东西给人看（所有页面都收在项目的工作台 `workbench.html` 里切 tab，见下），**交完就停，等点头再往下**；没点头不进下一道。

| 工序 | 谁做 | 输入 | 交给人看 | 把关（命令 / 标准） |
| --- | --- | --- | --- | --- |
| ① 选题判断 | 主 agent | 一句选题、原始资料；`vk new` 起项目 | `vk pages overview`：主题、一句话主线、观众、事实表、幕列表、预计时长 | 值不值得做、观众是谁说得清；每个数字在 `materials/facts.md` 有出处（01） |
| ② 审稿定主线 | 主 agent | 选题概览、facts.md | 文案台 `vk pages script`：一句一行，作者直接改口播、写「这一屏大致画什么」和备注，复制回对话后 `vk pages script --apply` 写回 timing.json | `vk check script` 无 ✗：第 0 秒开口、口播腔、术语、重复句；对话里提的点不等于观众要的点（02） |
| ③ 分镜 | 主 agent | 定稿的 timing.json、BRIEF.md | **先三选一风格**：主 agent 先定三个方向（图表形态、版式字体、配色、动效语言、信息密度明显不同；**只换配色不算三版**），每个方向交给一个独立 subagent 各做一版，互相看不到；每版只做开头 2～3 句（风格在开头就看得出、省成本），`vk pages styles` 并排比较，作者说「选 B」或「B 的开头 + C 的配色」。**再出完整分镜** `vk pages storyboard`：开头 15 秒每句一张、往后每幕抽一句关键帧，共 ≤10 张，截自真实 composition；没截的句子灰字列出 | 三版转灰度缩略图并排仍能一眼分出（图表形态和构图不同，不是换色）；画面照文案台写的 `shot` 做；每幕回答「屏上是什么、在干什么、观众明白了什么」（03） |
| ④ 观众试映 | **多个子 agent**，每个扮一类观众、各自一次独立的模型调用，互相看不到对方结论（默认小白路人 + 领域从业者，可加） | 只给逐句口播 + 分镜截图，不给资料和 BRIEF | `vk viewer panel materials/timing.json --png pages/frames/*.png` → `vk pages panel`：每个角色在哪划走、哪里没听懂、这期对他有没有用，外加「哪句被几个人点名」 | 主线断、开头没摆出问题这类致命问题改完再往下；被两个以上角色点名的句子优先改；概率和打分不当流量预测（10） |
| ⑤ 开头动效 | 主 agent | 分镜、试映后的稿子 | 前 5 秒动效（`vk preview` 出的 preview.html 里看开头） | `vk check opening`：第 0 秒开口、第一帧有内容、5 秒内把问题摆出来 |
| ⑥ 整片动效 | 主 agent | 开头定稿、全部分镜 | 静音的 `preview.html`（`vk preview`），在网页里通篇过，**不渲染** | `npx hyperframes check`；空屏、画面卡住、字太多、字出界（04） |
| ⑦ 配音·渲染·配乐 | 主 agent + **另一个模型只看成片答题** | 整片动效、定稿 timing | 带人声的整片预览 → 点头后 `vk render`、`vk deliver` 出片，再出封面和文案 | `vk qa --final` 无 ✗；看片答题（下面）；封面标题规格（05、08） |

**⑦ 的看片答题怎么做**（流程见 `references/06-checklist.md` 第二部分 2.2，还没有单独命令）：
1. 主 agent 从稿子和 facts.md 出 8–15 道选择题，A–D 外加一项「E 视频没讲」，题目在看成片之前写定。
2. 另开一个模型（另一家或另一个会话），**只给成片**（或按句抽帧 + 转写），不给稿子和资料，让它答题；每个 A–D 答案附时间戳和片中原话。
3. 原话对不上转写或截帧的按 E 算；选 E 的题就是「没讲清」，回到对应那一句改稿或改画面，改完 `vk render-seg` 只重渲那一段。

改片子中途的步骤：只改一段用 `vk render-seg <项目> --from 秒 --to 秒`，它会在接缝处和原片比对；出片后 `vk qa --final`；封面竖 3:4 + 横 4:3，标题 ≤ 20 字、话题 ≤ 5 个、无网址（08）。

## 命令

```bash
vk doctor                              # 查 node / python / ffmpeg / hyperframes / edge-tts
vk new <名字> [--size 1080x1920] [--style dark|paper]   # 起项目 + BRIEF + 系列包
vk check script materials/timing.json  # 稿子自查（配音前，不花钱）
vk voice <项目> [--engine edge|minimax] # 配音并按真实时长重排 timing.json
vk lipsync <项目> [--only 处id] [--yes]  # 真人出镜对口型（收费，先 --placeholder 看位置）
vk viewer script|opening|frames|panel …  # 观众模拟（要模型，--dry-run 只看提示词；panel 存 pages/panel.json）
vk pages overview|script|styles|storyboard|panel [项目] # 出给人看的页面：选题概览 / 文案台 / 三版风格 / 分镜页 / 试映报告（写到 项目/pages/）
vk pages styles [项目] --init A,B,C    # ③ 先复制出 styles/A、B、C 三份项目副本，各改各的风格（配色、构图、动效），写 STYLE.json（短名字 + 一句话）
vk pages styles [项目] --variants A,B,C # ③ 每版截开头 2～3 句，出 pages/styles.html 三版并排
vk serve [项目] [--port 8765]        # 本地服务（只监听 127.0.0.1）：用 http://127.0.0.1:端口/workbench.html 打开工作台，按钮变「发给 Claude」
vk inbox [项目] --wait [--apply]       # 阻塞到工作台发来新消息，打印并标记已读（--apply：文案有改就写回 timing.json）；--reply "一句话" 给页面回执
vk pages workbench [项目]              # 工作台 项目/workbench.html：①~⑦ 的页面和 preview.html 在一页里切 tab；其他 vk pages / vk preview 跑完自动刷新
vk preview <项目>                      # 单文件 preview.html（动效预览）
vk render <项目>                       # 渲染整片 -> renders/master.mp4
vk check opening|video <成片>          # 开头 / 成片自查
vk qa <成片> [--final]                 # L1 程序检查，一份报告
vk render-seg <项目> --from 12 --to 18 # 只重渲一段，无损换回，接缝比对
vk deliver <成片> [--bgm 配乐.mp3]     # 配乐 + 响度归一出片，再跑 qa --final
```

`vk` 在 `scripts/vk`（Python，需 3.9+），可软链到 PATH：`ln -s "$PWD/scripts/vk" ~/.local/bin/vk`。每个子命令 `-h` 有完整说明。项目里的 `series.json` 管画幅、署名、签名句、片尾卡、头像、配乐、安全区、阈值开关。

**交给人看的方式**：打开项目里的 `workbench.html`（单文件、离线可开、只做桌面端），顶部一排 tab 对应各道工序：概览（①）、文案（②，一句一行直接改）、风格（③，三版并排「选这张」）、分镜（③，一句一行带截图和意见框）、试映（④）、动效（⑥，嵌 preview.html，右边点句子跳转并记备注）、成片（⑦）；还没做到的 tab 灰着，写明该跑的命令。所有 tab 的改动（改稿、选风格、分镜意见、动效备注）汇总进右上「复制给 Claude」，粘回对话后文案部分仍用 `vk pages script --apply` 写回。作者只需要开这一个页面。

**agent 怎么接工作台的反馈（不用作者回终端粘贴）**：开工后先后台跑 `vk serve <项目>`（Claude Code 用 `run_in_background`），把 `http://127.0.0.1:端口/workbench.html` 给作者；再后台挂 `vk inbox <项目> --wait --apply`（`run_in_background` 或 Monitor）。作者在工作台点「发给 Claude」，这条命令就返回，内容是和「复制给 Claude」同格式的 JSON：文案改动已写回 `materials/timing.json`，风格选择、分镜意见、动效备注原样在输出里，由 agent 处理。处理完 `vk inbox <项目> --reply "已改好：…"`（页面会显示「Claude：…」和刷新按钮；画面改完用工作台动效 tab 里的「重建预览」或 `vk preview`），然后**再挂回去** `vk inbox --wait`。直接打开 `workbench.html`（file://）时没有服务，按钮是「复制给 Claude」，作者粘回对话，agent 用 `vk pages script --apply` 写回。

## 按需读哪个 reference

| 现在要做 | 读 |
| --- | --- |
| 选题、定主线、核事实 | `references/01-选题与主线.md` |
| 写稿子 | `references/02-稿子.md` |
| 分镜页、BRIEF、每幕怎么摆 | `references/03-分镜页.md` |
| 镜头、转场、入场、强调的参数 | `references/04-动效速查.md` |
| 配音、读音、配乐、可选进阶工具 | `references/05-配音配乐.md` |
| 找「哪里划走、哪里没听懂」（观众模拟，不是打分） | `references/10-观众模拟.md` |
| 真人出镜（底片、露脸句子、对口型） | `references/09-真人出镜.md` |
| 做完后验收（三层 checklist 与阈值） | `references/06-checklist.md` |
| 画面有毛病、不知道对应哪条 | `references/07-毛病对照表.md` |
| 封面、标题、文案 | `references/08-封面标题文案.md` |

画面部分遵循 `hyperframes` skill 的工作方式（故事线 → SPEC → 分镜 → 真实 composition 里摆镜头 → snapshot），不自造分镜格式。

## 硬规则

1. 事实先核对：数字、机制说法都对上 `facts.md` 的一条（论文节号或源码 `文件:行号`）；facts 里没有的不上屏、不进文案；推断标「推测」。
2. 对话里提到的点不等于观众要看的点：每个点进稿子前先问「观众要跟上主线需要它吗」。只讲对的版本，不写「不是 A，而是 B」去反驳观众本来就没有的误解。
3. 语速全片一致：稿子不写单句调速，嫌慢就删字。
4. 成片里不放网址、不写站外导流。
5. 定稿后重渲过的片子，发布前整片比对一遍；只抽几帧不算。改一段用 `vk render-seg`，它会在接缝处自动比对。
6. 收费引擎（minimax 配音、数字人对口型）开跑前先报价、等确认；对口型这类分段跑的，先跑一段看效果。
7. key 只走环境变量或本地 `.env`，不写进任何文件、日志或产物。
