# 从链接到可复核的设计数据

## 取样规则

1. 先看工作区有没有用户指定的原包和上次的 `sample.json`。复用时重新比对 SHA-256。用户指定当前版本时，先核验版本；旧包只可作为独立对照。不要改写旧项目。
2. 访问商店和官网，记录开发商、名称、包名、地域、版本、更新日、查阅日。Google Play 详情页的 `id` 通常是包名，App Store 数字 ID 不可当 Android 包名。短链先看最终公开详情页。仅当游戏身份唯一时决定样本。记录商店宣称与实际下载版本差异。
3. 依次看用户指定来源、发行商的公开下载、同产品可验证的公开分发页。可按包名和版本搜索 Uptodown、APKPure 等站点的公开版本记录，核对架构与分包。不要猜下载 API，下载按钮需从页面实际定位。遇到 HTML、失效签名链接、地区限制或账号要求，查看其他公开来源或用户已有包。不要使用修改版、破解包或需规避保护的文件。
4. 只把文件直链传入 `--download`。需页面点选时，用浏览器下载，保留原包并走 `--file`。不要把登录信息、授权头、URL 令牌或私密路径写进报告。来源字段去掉查询参数后，另把可公开复查的版本页写入证据表。

## 命令和依赖

以安装目录绝对路径设置 `S`，工作目录为本次新建的 `R`。以下是给执行代理的命令模板，变量均由代理根据实际来源填写。选一种取样方式。各脚本的输出目标都是尚未存在的目录。

```sh
python3 -B "$S/scripts/sample.py" "$PRODUCT_URL"
python3 -B "$S/scripts/sample.py" "$PRODUCT_URL" --package "$APP_ID" --download "$REAL_FILE_URL" --output "$R/sample"
```

已有本地样本时改用下式。没有版本限定时省略 `--version`，用户直接提供且未知公开来源时省略 `--source`。

```sh
python3 -B "$S/scripts/sample.py" "$PRODUCT_URL" --package "$APP_ID" --file "$LOCAL_PACKAGE" --source "$PUBLIC_VERSION_PAGE" --version "$VERSION" --output "$R/sample"
python3 -B "$S/scripts/resources.py" "$R/sample" "$R/inventory"
```

- 需要 Python 3.9+、curl、Java 和 Android SDK Build Tools 中的 aapt2、apksigner。优先使用已有环境，检查 PATH、ANDROID_HOME、ANDROID_SDK_ROOT 和本机 Android Studio。单脚本识别链接不需要 SDK。无 SDK 时先找可用安装或在本次目录准备合适工具；无法核验则单列未核验项，不得伪造签名结果。
- 检查 `sample/sample.json` 中的包名、版本、架构分包、签名摘要、文件指纹与 `other_payloads`。脚本查 ZIP CRC、单一主包、分包标识唯一、包名/版本码/签名一致，并核对存在的 XAPK 分包清单。相同证书表示分包一致。如要认定发行商身份，还需要可信渠道的对照指纹。额外检查 OBB、资源包及语言分包是否缺失。
- 遇到缺包、架构不符、CRC 异常或签名不一致时换正确样本。脚本有 5 GiB 下载、单归档 10 GiB 展开量及条目数限制，大包先评估空间再按实际游戏分块只读处理，不能把截断的文件当成完整样本。
- 外部数据只在隔离工作目录解析。不要执行下载的程序或脚本，不向用户设备安装未知 APK。不要把外部路径直接当成本地写入路径。

## 识别格式与编写适配器

先读 `inventory/summary.json` 和 `index.json`。按扩展名、目录、大小和少量文件头分组，检查引擎标志与资源入口。引擎提示只是线索。对 Unity 包执行第二遍索引。复用现有兼容环境，没有时可以用以下方式在项目内准备。

```sh
uv venv --python 3.11 "$R/.venv"
uv pip install --python "$R/.venv/bin/python" UnityPy==1.25.4
"$R/.venv/bin/python" -B "$S/scripts/resources.py" "$R/sample" "$R/index" --unity
```

- `index.json` 是各 APK 文件清单，`paths.json` 是可读 Unity ResourceManager 映射，`resources.json` 是命中的候选对象，`objects/<sha256>` 存储提取内容。以 `apk + entry + object + path` 定位对象。TextAsset 可保留原字节，MonoBehaviour 结构树的 SHA 指向导出的 JSON，不能代替 APK 的哈希。
- `issues.json` 记录读取失败或超过单项 128 MiB 的相关对象。`warnings.json` 中的非有限浮点在导出树中标为 `{"$nonfinite":"Infinity"}` 等，计算前应明确排除或单独解释。失败对象按类型和影响范围汇总，禁止简单忽略。
- 默认筛选为常见英文设计词。比对未入选路径、对象名和类型分布，用 `--match '实际命名正则'` 重跑到新目录。必要时用 `--match '.*'` 扫描全部受支持的类型，并控制磁盘和内存。检查同名映射、一个文件含多个对象、分包引用、Addressables 目录清单和 StreamingAssets。用项目适配器补充未覆盖的格式。不要把候选对象数直接写成关卡数。
- 非 Unity 游戏先检查普通 JSON、CSV、XML、plist、SQLite 和资源清单，确认实际文件头与编码。SQLite 只读打开，禁用扩展。只把 Lua/JS 当作文本提取常量。Cocos、Godot、Unreal 等按本地可读格式写独立解析器。二进制格式以实际结构定义和已核对样本为准。受保护内容、远程资源或未知字段保留为缺口，禁止推测补齐。
- 用本地化表、资源引用、说明文本和界面交叉核验字段意义、单位与启用条件。先查看一个小样，再构造数据字典、主键与引用表。每个重要明细至少能回到资源路径及记录定位符。报告仅导出研究所需的设计字段，原始资源留在本机。

## 关卡覆盖与变体对照

有限 Tiled JSON 且存在可区分的图层时可以复用 `tiled.py`。先抽查地图 JSON。`--paths` 是全路径匹配，必须定义 `family` 与数字 `level` 两个命名组。`--layers` 只选择实际参与棋盘的 tilelayer。以下规则只对应 Match Villains 7344，其他游戏从路径分布重新推导。

```sh
python3 -B "$S/scripts/tiled.py" "$R/index" "$R/maps" \
  --paths 'levels/(?P<family>(?:0|6|7|8|10|11|13|14) - [^/]+)/(?:level_)?(?P<level>\d+)(?: - .+)?' \
  --layers 'Tile Layer \d+'
```

1. 读取 `levels.json`、`coverage.json`、`issues.json`。检查未匹配地图、缺号、重号、无格位、尺寸、层数、步数和特殊命名。示例中的 `level_` 若遗漏，会漏掉回流关。手动回看主线与分支各自的样本。
2. 脚本保留原始格位值，汇总 GID 时移除翻转标记，初步提取 move/moves、popup、Objectives。按游戏补充目标别名、障碍层、遮罩、Spawner、Set、格位标记、奖励与章节。嵌套、无限地图、编码图层或非 Tiled 关卡须另写适配器。缺失步数保持 null。
3. 明细按系列、关号、实验组、地区或其他必要维度联合去重。完全相同的棋盘被重复引用时保留每次引用，另算唯一内容数。比较同号变体时列出步数变化、目标变化、尺寸/层数、变化格位，避免把重排列表重复计成新关。
4. 输出覆盖表。每类列出候选、匹配、成功、失败、排除理由、唯一内容、关号范围、缺失字段和来源。用第二种方式核对，例如配置清单对照资源对象数、引用表反查目标、随机抽查原文。
5. 本次案例校验值仅对原样本适用。主线 5,500，变体 322，回流 47，小游戏 181，共 6,050 条棋盘记录、6,049 个不同内容，另有 Master 重排引用。不要把这些数字、分类或字段当作新游戏的默认值。

## 没有安装包时

记录尝试过的来源和具体障碍。可先用官方说明、可核实的公开画面及用户提供的资料整理证据表和可支持的系统图，版本标为公开资料及日期。不要声称完成包体、全量关卡或实玩。若连游戏身份都无法核实，先请求能定位的链接或文件，不生成虚假报告。
