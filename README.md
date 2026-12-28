# game-teardown · 用 Codex 拆解一款游戏

给 Codex 一个游戏链接或你有权分析的本地样本，让它核对版本、整理可读数据、写分析脚本，把设计问题做成可查表、可离线看的中文报告。

**[下载 Skill](https://github.com/hxgame-dog/game-teardown/releases/latest/download/game-teardown.zip)**　·　[看《Tidy Room!》案例](examples/tidy-room/)　·　[下载单文件报告](https://github.com/hxgame-dog/game-teardown/releases/download/v1.0.0/tidy-room-report.html)　·　[下载完整研究资料](https://github.com/hxgame-dog/game-teardown/releases/download/v1.0.0/tidy-room-study.zip)

[![《Tidy Room!》离线研究手册首页](media/report.png)](examples/tidy-room/)

## v1.1 的报告交互

[下载新版离线示例](https://github.com/hxgame-dog/game-teardown/releases/download/v1.1.0/interactive-demo.html)　·　[查看字段说明](skills/game-teardown/references/field-guide.md)

- 在回放截图里点选订单与托盘，拖动第 82 步到第 83 步，再跳回同一行数据。
- 从 4 × 3 影响矩阵查证据，比较 899 与 900 币，切换同局续关次数，查看 48 组本地参数的计算结果。
- 新的报告封面、图文导读与 4K 图使用统一配色。新版输入可按证据选择交互，旧版定义仍能构建。另提供 [音效分析与打包方法](skills/game-teardown/references/audio.md)，仓库及发行附件不包含游戏音频。

## 第一次使用

1. 下载上方的 `game-teardown.zip`，解压后保留完整的 `game-teardown` 文件夹。里面包含说明、脚本、图表和网页模板。
2. 将它放进项目下的 `.agents/skills/`，或放进个人目录 `~/.agents/skills/` 供多个项目使用。检查文件路径的末尾为 `.agents/skills/game-teardown/SKILL.md`，避免多套一层文件夹。
3. 在 Codex 打开项目，输入 `$game-teardown` 选中技能并附上链接。若技能列表未更新，重启 Codex。详见 [Codex Skills 文档](https://developers.openai.com/codex/skills/)。

在 macOS 或 Linux 的项目根目录也可以用命令安装。若已有同名目录，请先对比版本。

```sh
mkdir -p .agents/skills
curl -fL https://github.com/hxgame-dog/game-teardown/releases/latest/download/game-teardown.zip -o game-teardown.zip
unzip -n game-teardown.zip -d .agents/skills
```

### 第一轮，确认研究对象

```text
$game-teardown 帮我拆解这款游戏
https://play.google.com/store/apps/details?id=com.CircleGames.TidyRoom

先说明玩家一局里要做哪些选择，再核验能拿到的版本和关卡范围。
把可验证事实、推算和待验证项分开，保留来源与关号。
```

### 接着追问策划真正要做的决定

- **关卡**　找出两条订单都差最后一件时，临时托盘是怎样被占满、又怎样腾空的。列出关号、步数和原始证据，抽一关做逐步回放。
- **商业化**　保持关号、续关次数不变，比较 899 和 900 金币时的价格、支付资格和视频选项。区分买过金币与拥有去广告权益。
- **分层和难度**　哪些条件可读，哪些能追到实际行为？逐项检验付费、广告 CPM、连败和余额对广告频率、续关价格及关卡的影响。
- **合并交付**　保留已有明细和图表，加入带来源的游戏截图，合成离线 HTML。为没有取得实际画面的功能单独标注证据。

## 用案例试跑

在仓库根目录运行以下命令，只需 Python 3.9+，无需游戏包或联网。

```sh
python3 -B examples/tidy-room/replay.py
```

它会把 80 条公开攻略中的 3,725 单和 15,266 步重算一遍。两篮各差一件时，拾取步占 18.5%，暂存次数占 78.6%。[查看计算口径、交互效果和示例报告的构建步骤](examples/tidy-room/)。

## 工具与适用范围

| 要完成的工作 | 用到的文件与依赖 |
| --- | --- |
| 选择样本、核对游戏和版本 | [工作流](skills/game-teardown/SKILL.md)、[采样说明](skills/game-teardown/references/extraction.md)。处理 Android 包时需 Python 3、Android SDK Build Tools、Java，下载可能用到 curl |
| 分析玩法、数值与系统 | [研究问题](skills/game-teardown/references/research.md)。根据资源格式选用 Python、UnityPy 或其他读取工具。Codex 需要为各游戏编写适配逻辑 |
| 离线报告与 4K 图 | [数据格式](skills/game-teardown/references/delivery.md)、[网页模板](skills/game-teardown/assets/report.html)。需要 Python、Node.js、Playwright、Chrome 或 Chromium、中文字体 |

通用模板提供图表、明细检索、截图标注、逐步回放、矩阵、对照和查表试算。示例重建一张图和四张表。完整 17 章报告仍保留在 v1.0.0。专属玩法规则、坐标推算与数据适配要按新样本编写。

只使用获授权的样本和公开资料。遇到无法核实的内容，保留缺口。请尊重游戏、图像和原始资料权利人的权利。仓库与附件均不提供安装包、完整游戏资源或账号数据。

[所有发行版本与校验值](https://github.com/hxgame-dog/game-teardown/releases)
