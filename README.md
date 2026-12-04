<div align="center">

# vibe-video-pipeline

**一条硬核知识讲解视频，拆成 7 道工序，每道都有人把关。**

把它交给 Claude Code 或 Codex（能替你写代码、跑命令的 AI 助手），说一句「做一条讲 ××× 的视频」。它按工序往下做：选题、定主线、分镜、找几个 AI 扮观众试映、做动效、配音、出片；每道工序交一个页面给你看，你点头才进下一步，最后过几十项自动检查。画面是用网页技术（HTML）写出来的动效，不用剪辑软件。

**[🌐 官网：在线看样片和 7 道工序](https://managerzhang10.github.io/vibe-video-pipeline/)** · [English](https://managerzhang10.github.io/vibe-video-pipeline/en/)

![license](https://img.shields.io/badge/license-MIT-blue) ![stars](https://img.shields.io/github/stars/ManagerZhang10/vibe-video-pipeline?style=social)

觉得有用就点右上角 ⭐ Star，能让更多做知识内容的人看到它。

</div>

<p align="center"><img src="docs/media/showcase/wall.jpg" width="860" alt="用这套流程做出的样片"></p>

---

## 7 道工序

很多「一句话出片」的工具，一次生成整条，哪里不对只能整条重来。这里反过来：越便宜的步骤越往前放（改稿 < 改画面 < 重新配音），每道工序单独交付、单独把关，问题在最便宜的那一步就被拦下。

```mermaid
flowchart LR
  A[① 选题判断] --> B[② 审稿定主线] --> C[③ 分镜]
  C --> D[④ 观众试映]
  D --> E[⑤ 开头动效] --> F[⑥ 整片动效] --> G[⑦ 配音·渲染·配乐]
  D -. 逻辑断了 / 没人想看 .-> B
```

| 工序 | 谁来做 | 交给你看的 | 怎么把关 |
| --- | --- | --- | --- |
| ① 选题判断 | 主 agent | 选题概览页（`vk pages overview`） | 这期讲什么、观众是谁、值不值得做 |
| ② 审稿定主线 | 主 agent | 概览页里的一句话主线和事实表；文案台（`vk pages script`）里直接改每句口播、写画面描述和备注 | 每个数字都要在事实表里找得到出处；查口播腔、术语、句子重复 |
| ③ 分镜 | 主 agent | 先出三版风格（`vk pages styles`，每版只做开头 2～3 句，并排三选一），选定后出分镜页（`vk pages storyboard`）：开头密、往后抽关键帧，≤10 张真实画面截图 | 画面照文案台里写的描述做；每一镜回答「屏上是什么、在干什么、观众明白了什么」 |
| ④ 观众试映 | **多个子 agent**，各扮一类观众（默认小白路人 + 从业者，可自定义） | 试映报告页（`vk viewer panel` → `vk pages panel`） | 每个角色说哪里逻辑断、哪里听不懂、哪里想划走、这期对他有没有用；标出哪句被几个人点名 |
| ⑤ 开头动效 | 主 agent | 前 5 秒的动效预览 | 第 0 秒开口、第一帧有内容、5 秒内摆出问题 |
| ⑥ 整片动效 | 主 agent | 网页里直接播的整片预览（`vk preview`），不用渲染 | 空屏、画面卡住、字太多、字出界 |
| ⑦ 配音·渲染·配乐 | 主 agent + **另一个模型看片答题** | 成片、封面、标题、文案 | 几十项程序检查（`vk qa`）；另一个模型只看成片做 8–15 道选择题，答不上来就是没讲清 |

### 每道工序交给你的页面

<p align="center"><img src="docs/media/pages/overview.jpg" width="800" alt="选题概览页：一句话主线、事实表、幕列表"></p>

①② 选题概览页（`vk pages overview`）：主线是哪一句、观众是谁、用到了哪些事实和出处、每幕多长；稿子定下来后底部列出逐句稿子。一屏看完，先确认方向没跑偏。

<p align="center"><img src="docs/media/pages/storyboard.jpg" width="800" alt="分镜页：开头每句一张、往后抽关键帧的真实画面"></p>

② 文案台（`vk pages script`）：在网页里直接改每句口播，写这一屏大致画什么和备注，改完一键复制回对话。③ 先三选一风格（`vk pages styles`：三版差异大的表达风格，每版只做开头 2～3 句，并排比较，开头最决定观众留不留、风格在开头就看得出），选定后看分镜页（`vk pages storyboard`）：开头每句一张、往后每幕抽一张关键帧，共不超过 10 张，都从真实动效里截，用来先把表达风格定下来；不对的地方直接指出是第几句。所有页面都收在项目的工作台 `workbench.html` 里（单文件、离线可开），顶部一排 tab 切换，改动汇总到一个「复制给 Claude」。④ 的试映报告页（`vk pages panel`）同样按句号列出每个观众角色在哪想划走、哪里没听懂。

---

## 样片

### 硬核 AI 讲解

| | 标题 |
| --- | --- |
| <img src="docs/media/showcase/gen01-noise.gif" width="160"> | [生成式模型是如何生图的？](https://www.douyin.com/video/7699898193374416169) |
| <img src="docs/media/showcase/vlm-15min.gif" width="160"> | [15 分钟看懂多模态大模型怎么看图](https://www.douyin.com/video/7702450086890048768) |
| <img src="docs/media/showcase/gen07-ref-image.gif" width="160"> | [文生图 / 图生图架构有何区别？](https://www.douyin.com/video/7702076331831446827) |
| <img src="docs/media/showcase/var.gif" width="160"> | 字节投毒实习生的 VAR 如何拿下 NeurIPS 最佳论文 |
| <img src="docs/media/showcase/gen06-rl.gif" width="160"> | [RL 怎么用到生图模型上？](https://www.douyin.com/video/7702075256118316298) |
| <img src="docs/media/showcase/distill-12.gif" width="160"> | [蒸馏怎么让生图只走 4 步？](https://www.douyin.com/video/7703591194940509481) |

### 换个题材、换个画风

下面三条各 20 秒，都是从一句选题开始由 agent 做完的；画面角落的圆形头像是「头像主持人」组件，说话时会跳动、在转折处放大，不想露脸时用它代替真人。点标题看有声完整版。

| 历史 | 财经 | 心理 |
| :---: | :---: | :---: |
| <img src="docs/media/demos/history.gif" width="240"> | <img src="docs/media/demos/finance.gif" width="240"> | <img src="docs/media/demos/psych.gif" width="240"> |
| [赤壁之战：八十万大军怎么输给几万人](docs/media/demos/history.mp4) | [英伟达：营收翻倍，股价为何还跌](docs/media/demos/finance.mp4) | [乌合之众：聪明人一进人群为什么变笨](docs/media/demos/psych.mp4) |

片中论文插图、模型演示片段版权归原作者。

想看更多动效：姊妹项目 [VividPaper](https://github.com/ManagerZhang10/vividpaper) 有 7 个「3 分钟看懂经典论文」的交互页，双击就能在浏览器里播。

---

## 适合谁

| 适合 | 不太适合 |
| --- | --- |
| 知识、科普、原理讲解：AI、科技、历史、经济、心理、健康、学科知识都行 | 纯实拍、Vlog、街采 |
| 不想露脸或没有剪辑团队的人：全程动效 + 配音 | 以剪辑和镜头语言为卖点的内容 |
| 真人口播博主：录一段自己的出镜底片，开场、转折、收尾自动对上口型露脸，中间交给动效图解 | 需要逐帧手工精修特效的商业片 |
| 已有账号、想把「图解」这一块交给 AI 的博主 | |

**真人出镜也能做。** 只录一次几十秒的出镜底片，之后每期按新稿子只改嘴型（sync-3 对口型），不用每期重拍。露脸放在开场设问、章节标题、转折和收尾这几句，约占全片两成，其余时间画面让给动效。样片里的 VAR 那条，就是带真人对口型小窗的版本。

**风格不会被锁死。** 配色、字体、字幕、片头片尾都是配置项；画面每一期都是按这期内容现做的，不是套固定模板。

---

<details>
<summary>每条片子都守的 6 条做法</summary>

1. **第 0 秒就开口，第一句就是问题**，不说「大家好」。
2. **5 秒内摆出全片最重要的问题**，问得具体、反直觉，最好带一个圈外人也听过的人或事。
3. **第 1 秒画面里就有看得懂的东西在变**，比如一团噪声变成一只猫。
4. **大白话**：术语能不用就不用，非用不可就在第一次出现时讲清它是干嘛的。
5. **一图胜千言**：说「A 流向 B」，画面上就真有东西在流，不是一张写着「A→B」的字卡。
6. **像看剧一样线性往下走**，观众不用拉进度条回看。

这几条每条片子出片前都会被自动检查（见下面「自动检查」）。

</details>

---

## 开始之前：要什么、花多少、要多久

| | 说明 |
| --- | --- |
| 账号 | 一个能用 **Claude Code** 或 **Codex** 的订阅账号（各家都有按月订阅，价位以官网为准）。国内使用需自行解决网络。 |
| 电脑 | Mac 或 Linux。Windows 用 **WSL**：它是 Windows 里自带的一个小 Linux 环境，装好后就像多了一个终端窗口，[微软官方安装说明](https://learn.microsoft.com/zh-cn/windows/wsl/install)。 |
| 默认花费 | 配音默认用免费的机器声，**不需要额外花钱**。可选付费：声音克隆按字数计费、对口型按视频秒数计费，量级以官网为准。 |
| 做一条要多久 | 约 1 小时。7 道工序每道停一次等你点头，其余时间 agent 自己跑。 |

完全没用过命令行？照着 [**docs/上手指南.md**](docs/上手指南.md) 一步步来，Mac 和 Windows 各有一套。

## 快速上手

先认几个词：

- **Claude Code / Codex**：能在你电脑上写代码、跑命令的 AI 助手，在终端里对话。
- **agent**：指上面这种会自己动手干活的 AI。
- **skill**：教 agent 做某件事的一套说明书和工具，本仓库就是一个。
- **HTML 动效**：用网页技术写出来的动画，逐帧渲染成视频。
- **vk doctor**：本项目自带的体检命令，告诉你电脑还缺什么。

**方式一：让 agent 帮你装。** 把下面这句话复制给 Claude Code 或 Codex：

```text
从 https://github.com/ManagerZhang10/vibe-video-pipeline 安装 vibe-video-pipeline 这个 skill，装好后运行 vk doctor 告诉我还缺什么，并帮我补齐。
```

**方式二：自己装。**

```bash
git clone https://github.com/ManagerZhang10/vibe-video-pipeline.git
ln -s "$PWD/vibe-video-pipeline/skills/vibe-video-pipeline" ~/.claude/skills/vibe-video-pipeline
./vibe-video-pipeline/skills/vibe-video-pipeline/scripts/vk doctor   # 看还缺什么
```

然后跟 agent 说：「做一条讲 ××× 的知识视频」。

还需要 Node 22+、Python 3.10+、ffmpeg 三样工具，缺了让 agent 帮你装就行。第一次怎么说、会看到哪些页面，见 [docs/上手指南.md](docs/上手指南.md)。

### 不想装整套？先用单点工具

这些不用装环境，复制给任何一个 AI 都能用：

- **开头 5 秒自检**：把稿子前三句贴给 AI，按 [checklist](skills/vibe-video-pipeline/references/06-checklist.md) 的「开头」一节逐条检查。
- **查稿子的口播腔和术语**：按 checklist 的「稿子」一节。
- **看片挑毛病**：[毛病对照表](skills/vibe-video-pipeline/references/07-毛病对照表.md)：「看到什么 → 多半因为 → 怎么改」，附可直接复制给 agent 的返工指令。

---

## 进阶：用自己的声音、加数字人

默认配音是免费的机器声，能用但一听就是 AI。想更像真人：

| 想要 | 推荐 | 说明 |
| --- | --- | --- |
| 用自己的声音 | **MiniMax** 语音合成（声音克隆） | 录一小段自己的声音就能克隆，按字数计费；官方接口或 fal 都能调，密钥放在环境变量里，别写进文件 |
| 画面一角有个会说话的「自己」 | **sync-3**（sync.so）对口型 | 给一段自己的出镜底片，按配音生成口型同步的小窗 |

两样都是可选的，费用以官网为准。接入方法见 [`05-配音配乐`](skills/vibe-video-pipeline/references/05-配音配乐.md)。

---

## 自动检查

每条片子在给你看之前，会先过一遍自动检查，没过的自己修：

<p align="center"><img src="docs/media/anim/gate.gif" width="800" alt="自动检查：第 0 秒没开口、空屏一帧，都会被拦下"></p>

<details>
<summary>检查分三层（点开看）</summary>

- **程序检查**（`vk check`、`vk qa`）：纯代码就能判，比如第 0 秒有没有开口、有没有空屏和画面卡住不动、同屏字是不是太多、字有没有跑出屏幕边缘、音量是不是合适。
- **逐条核对**（agent 按 checklist 第二部分做，没有单独命令）：按这期的稿子列一份知识点清单，逐条看「讲到没有、讲对没有、演出来没有」；再让另一个模型只看成片做几道选择题，答不上来的就是没讲清楚。
- **质量打分**（agent 按 checklist 第三部分让模型打）：开头抓力、大白话、画面、故事性、声音，五项各打 1–5 分，用来找问题，不用来定生死。

完整清单：[06-checklist.md](skills/vibe-video-pipeline/references/06-checklist.md)。三层结构参考了论文 [VibeVideoBench](https://arxiv.org/abs/2610.35864)，条文是按我们的生产经验重写的。

</details>

<details>
<summary>改一句话不用重渲整片（点开看）</summary>

<p align="center"><img src="docs/media/anim/partial-render.gif" width="800" alt="分段渲染"></p>

画面是 HTML 动效，每一帧都是算出来的，改了哪一段就只重渲那一段，拼回去后在拼接处抽帧比对，确认没有跳帧。

</details>


更多做知识类短视频的通用经验（平台怎么分流量、怎么选题、看什么数据）：[`docs/自媒体运营经验.md`](docs/自媒体运营经验.md)。

---

## 常见问题

**不会写代码能用吗？** 能。代码是 agent 写的，你只在 7 道工序的交付处看和拍板。但你需要会装 Claude Code 或 Codex，[上手指南](docs/上手指南.md)里有逐步说明。

**要花多少钱？** 本仓库免费。你需要一个能用 Claude Code 或 Codex 的订阅；默认配音免费。声音克隆、对口型是可选的付费服务。

**只能做 AI 题材吗？** 不是。上面就有历史、财经、心理的样片；流程和检查对任何知识讲解都适用。

**片子能直接发吗？** 能。成片、封面、标题、文案都会给你；发布这一步留给你自己。

---

## 许可

代码与文档：MIT。样片中的论文插图、模型演示片段版权归原作者，仅作展示。

作者：张指导
