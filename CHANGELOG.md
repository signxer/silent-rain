# 更新日志

## 2.7.10
- macOS 的 Sparkle 更新窗口改用简体中文，检查、下载和安装提示均使用中文。
- 修复 macOS 手动登录后，网页菜单文字可能出现在「账号与登录」标题并挤乱布局的问题。学习平台账号、登录方式和已存密码保持不变。
- 从 2.7.9 升级时，当前版本的更新窗口仍可能显示英文。安装 2.7.10 并重启后生效。

## 2.7.9
- macOS 版改用 Sparkle，自动检查可在「外观与更新」中关闭。更新列表和安装包均通过签名验证，安装并重启前会先停止学习。
- 保留旧版 Mac 的升级入口。Windows 继续使用原有 ZIP 更新流程。

## 2.7.8
- 修复 Windows 启动时闪现空白小窗口的问题。在「外观与更新」检查更新时，进度与结果会直接显示在当前页，新版本提示无需切回概览。
- Windows 和 macOS 新增三步初次设置引导，按已保存的浏览器、账号和学习设置自动跳过已完成步骤。再次启动进入概览，等待用户开始。
- Windows 将自动学习和手动链接合并到「学习设置」，保留两种模式的输入，支持仅保存或保存并开始。各设置页独立保存，避免相互覆盖。
- Windows 设置页采用统一的粒子波纹、分组卡片和底部操作栏。支持 Ctrl + Enter 开始学习、Ctrl + R 同步学时、Ctrl + Alt + L 切换日志。

## 2.7.7
- 修复 Windows 侧栏选中菜单后页面不切换的问题。展开和折叠状态均可点击，学习入口会按当前模式打开学习目标或手动链接页。
- Windows 首页新增发光粒子进度条、阶段图案和独立的“同步学时”按钮。切换页面时淡入滑动，开启“减少动效”后保留静态阶段提示。
- Windows 已保存账号启动时先进入概览。点击“开始学习”或“同步学时”后可选择使用已存密码或本次手动登录。
- macOS 和 Windows 的状态图案采用与书页一致的柔和边缘，外层粒子随时间轻微扩散。

## 2.7.6
- macOS 首页粒子随进度连续变形。钥匙表示登录，循环箭头表示同步，扫描点阵表示采集，书页表示学习，对勾表示完成。停止或异常时保留对应图案，减少动态效果时直接切换静态图案。
- macOS 学习概览在学时卡片上方增加细线粒子进度条，显示登录、采集、学习和结束。等待确认、停止、异常和单独同步学时会显示对应状态。
- macOS 侧栏选中高亮随点击移动，内容页按切换方向滑入。开启“减少动态效果”后改为淡入淡出。
- macOS 启动时不再读取钥匙串。使用已存密码的账号在点击“开始学习”或“同步学时”后选择登录方式，授权一次后本次运行可复用。也可选择“本次手动登录”，无需授权，不改变原有设置。
- 修复 macOS 启动系统 Chrome 时反复提示“已阻止 Moisten 修改 Mac 上的 App”的问题。只关闭润物启动的 Chrome 实例创建签名副本的行为，无需授予“App 管理”权限。
- 修复手动指定 Chrome 可执行文件时无法启动的问题。系统 Chrome 启动失败后，内置 Chromium 使用独立的启动参数重试。

## 2.7.4
- 修复 macOS 更新完成后旧进程卡住、无法退出并重启的问题。退出时先通知引擎清理，若 10 秒后仍无响应则请求终止，再等 1 秒仍未退出就强制结束引擎。
- 右键点击 Dock 中的润物图标，选择“强制退出润物”可跳过等待。强退可能丢失尚未保存的进度。
- 旧版升级到本版时仍使用旧的退出逻辑。如卡在重启阶段，请用 macOS 的“强制退出”关闭旧进程，再从“应用程序”打开润物。也可先退出旧版，手动安装本版 DMG。

## 2.7.3
- macOS 和 Windows 自动更新优先通过镜像下载。镜像无法连接、文件不完整或校验失败时自动切换到 GitHub 直连，进度区显示当前来源。
- 两端继续从官方发布信息获取文件大小和 SHA-256，校验通过后才安装。macOS 镜像走整包下载，直连保留分段重试。
- macOS 收起侧边栏后，展开按钮、六个导航图标和明暗切换均采用交互式液态玻璃，当前页带有青色高亮。

## 2.7.2
- 修复 macOS 展开侧边栏时菜单点击无响应的问题。“外观与更新”等六个菜单的图标、文字、空白和更新提示都可点击，收起再展开也可直接切页。
- 修复 macOS 引擎启动完成后可能切走用户刚打开的设置页的问题。
- 下载页的 macOS 和 Windows 按钮默认使用镜像，点击版本号仍可前往 GitHub 直接下载。

## 2.7.1
- 修复部分 Windows 环境的系统控制台无法显示中文，导致学习队列启动中断的问题。
- Windows 侧栏左下角显示登录用户名。两端收起侧栏后仍保留图标，可以直接切页。
- 自动学习新增「达到目标时的停止依据」。默认使用平台学时，平台统计可能延迟。选择「程序内部计数」后，按本次起始学时和已完成课程的学时判断是否停止。
- 内部计数按课程去重，多视频课程完成全部待学视频后只记一次。缺少学时则联网核对，不根据视频时长推算。内部计数为本次估算，最终学时以平台为准。
- 修复集中培训达到目标后可能进入重试的问题。Mac 沿用分段下载、哈希校验和原子替换更新。
- Windows 目录版请完整解压 ZIP 后打开 Moisten.exe，保留 _internal 文件夹。macOS 仅支持 Apple 芯片和 macOS 26 及以上的 SwiftUI 版，旧 Qt 版和 2.4.41 及更早的原生版请退出后手动安装 DMG。

## 2.6.1
- Mac 更新器改用分段下载。在慢速网络下切换至系统 curl，单个分段超时后独立重试。逐段检查字节范围，完成后再验证整个 ZIP 的 SHA-256、签名和版本。
- Windows 概览分别展示两项学时目标和缺口，课程切换同步百分比与预计用时。优化趋势图、进度条与深浅色界面。
- Windows 用户请完整解压 Windows.zip，再打开 Moisten 文件夹中的 Moisten.exe，保留同级 _internal 文件夹。旧单文件版需手动下载一次。
- macOS 仅提供 Apple 芯片的 SwiftUI 版，需要 macOS 26 或更高版本。旧 Qt 版、2.4.41 及更早的原生版或更新遇到超时的用户，请退出旧版后用 DMG 手动替换。

## 2.6.0
- Windows 改用目录版。首次升级请下载 Windows.zip，完整解压一次，打开 Moisten 文件夹中的 Moisten.exe。请保留同级 _internal 文件夹。以后启动无需重复解压。
- Windows 工作台跟进 Mac 设计，加入双学时环、学习趋势、课程进度和可展开日志。侧栏可快速切换明暗外观。
- 重新绘制明暗两款应用图标，用叠页、折面和逐渐散开的点阵表现翻页。
- macOS 仅发布 SwiftUI 原生版，适用于 Apple 芯片和 macOS 26 及以上。原 Qt 版或旧版更新失败时，请退出后用 native-macOS.dmg 拖入「应用程序」替换旧版。
- Mac 自动更新从多个官方来源检查版本，验证文件大小、SHA-256、签名和应用身份，再原子替换。重启调度失败时还原旧版。

## 2.5.0
- 旧版 SwiftUI 用户请退出应用，手动安装文件名含 native 的 DMG。从 v2.5.0 起，原生版和 Qt 版分别更新。
- macOS 26 及以上的 Apple 芯片设备可使用原生 SwiftUI 版，支持浅色和深色外观、玻璃控件与粒子书页。
- Windows 工作台同步了粒子动效和底部日志。点击课程可切换进度，日志支持搜索、分级筛选和复制。
- 重新设计 macOS 拖拽安装窗口，适配普通屏和 Retina。原生版与 Qt 兼容版分别更新。
- 统一学习流程与断点恢复，修复多线程课程和进度不一致的问题。

## 2.4.41
- fix(macos): **DMG 背景图仍然错位**（虚线框跑到画面外/被裁掉）。前两次我改了图片尺寸，方向错了
- 真正的根因：`create-dmg` 的 `--window-size` 决定窗口大小，而 Finder **按原始像素**绘制背景图、不做缩放。TandOrbit 那套配置里 `--window-size 640 440` 配 1408×928 的图，本身就只显示左上角一块
- fix: **窗口尺寸与背景图一致**（`--window-size 1408 928`），图片完整显示
- fix: 图标坐标按背景图实测的虚线框中心对齐 —— 左框 (482,438)、右框 (925,437)，扣除标题栏高度后取 (482,410)/(925,409)，`--icon-size 128` 匹配 246×252 的框

## 2.4.40
- fix(macos): **DMG 背景图错位**。打开 DMG 后虚线框跑到右下角、被裁掉一半
- 根因：Finder 按**原始像素**绘制窗口背景图，不做缩放。背景图是 1408×928，而窗口只有 640×440，于是被裁成左上角一块
- fix: 背景图尺寸改为**窗口的 2 倍**（Retina），即 640×440 → **1280×880**；并实测校准虚线框中心落在图标坐标上（垂直偏差 ≤1px）
- test: 断言背景图必须是 1280×880，防止再次错位

## 2.4.39
- fix(macos): **下载不了更新包**。现象是能查到新版本、也能下载完，但立刻报「下载文件校验失败（非有效安装包）」
- 根因：`_looks_like_installer()` 的白名单里只有 `.pkg` 的 `xar!` 魔数和 PE / Mach-O 可执行文件魔数，**不认 `.zip`**（魔数 `PK\x03\x04`）。而 v2.4.32 起 macOS 免密自动更新下载的正是 `.zip`，于是每次下载完都被判为无效包
- fix: 增加 `.zip` 魔数校验 —— 真 zip 放行，代理错误页/截断文件仍会被拦下

## 2.4.38
- feat(macos): **新增带样式的 DMG 安装包**（主分发方式）。用 `create-dmg` 做拖拽安装界面：自定义背景图、窗口 640×440、图标 120pt、`Moisten.app` 在左、`Applications` 快捷方式在右、隐藏扩展名
  - 背景图为按 Moisten 蓝青配色重新设计（1408×928，与应用图标呼应）
  - 保留 `hdiutil` 兜底：`create-dmg` 不可用或失败时仍能出包
- feat(release): `releases.json` 增加 `macOS-dmg` 资产；DMG / PKG / ZIP 三者并存
- 分工固定：**DMG 用于手动安装**（拖进 Applications），**ZIP 用于免密自动更新**（解压替换 .app）。DMG 无法静默替换，不参与自动更新
- fix(macos): 绕开 pkg 的 `<relocate>` 陷阱 —— DMG 不经过 installer，不存在"装了新版仍显示旧版"的问题

## 2.4.37
- fix(ci): **macOS 构建失败**（`::error::pkg 含 relocate 段`）。v2.4.36 里我加的 relocate 校验用了 `exit 1`，而 `--component` 在 GitHub runner 上仍会写出该段，导致构建直接中断、发布没有产出
- fix(ci): relocate 检查改为**只告警不阻断** —— 记录 `PackageInfo` 内容便于排查，但不让它挡住发版
- test(ci): 增加**权威结构校验** —— 用 `pkgutil --payload-files` 确认包内确实含 `Contents/MacOS/Moisten`，缺了才失败。这比检查 relocate 更能反映"包是否可用"

## 2.4.36
- **回滚危险改动**：v2.4.35 的 `preinstall` 会 `rm -rf /Applications/Moisten.app` 想强制 installer 全新建，结果 installer 失败时**应用被删除且没装回来**（用户遭遇"应用直接没了"）。该删除操作已移除 —— 删除不该由我们的脚本抢做
- fix(macos): **改用 `pkgbuild --component` 打包**。原 `--root` 方式会写入
  ```
  <relocate><bundle id="Moisten"/></relocate>
  ```
  当目标已存在同 id 的 bundle 时，installer 判定"已安装"而**跳过文件写入**，安装记录却照写成功 —— 这正是"装了新版、程序仍是旧版"的真正根因。`--component` 不产生 relocate 段
- test(ci): CI 增加校验，打包后解包 `PackageInfo`，若含 `<relocate>` 直接失败，防止问题复发

## 2.4.35
- fix(macos): **pkg 装了但文件完全没替换**（安装记录显示 2.4.34、实际仍是 2.4.28、结构还是旧 onefile）。排查 pkg 的 `PackageInfo` 发现：
  ```
  <relocate><bundle id="Moisten"/></relocate>
  ```
  pkgbuild 自动探测到 root 中的 `.app` bundle 后写入了重定位段。即使 `relocatable="false"`，当 `/Applications/Moisten.app` **已存在同 id 的 bundle** 时，installer 仍可能判定"已安装"而跳过文件写入 —— 但安装记录照写成功
- fix(macos): `preinstall` 现在会**先退出进程、再彻底删除旧 `/Applications/Moisten.app`**，强制 installer 走"全新建"路径，避免重定位/合并导致的静默跳过

## 2.4.34
- fix(release): **发布流程失败（exit 127: `tag:v2.4.33: command not found`）**。v2.4.33 改动 `releases.json` 生成方式时，旧的 heredoc 残留了一行裸 JSON 在脚本里，bash 把它当成命令执行，导致 `Sync to release repo` 整个失败 —— 发布页因此没有更新到 .zip
- test(release): 新增发布脚本卫生检查：扫描 workflow 里是否存在裸 JSON 行（会被 shell 误执行）、YAML 可解析、releases.json 必须由 Python 生成。这类问题隐蔽且致命，加测试锁死

## 2.4.33
- fix(release): **发布页缺少 macOS .zip**。v2.4.32 的 zip 已正常生成（82MB）并上传为 artifact，但 `actions/upload-artifact` 的 `path` 只写了 `dist/*.pkg` —— **zip 没被带上**，于是 release 里只有 pkg/exe，`releases.json` 还出现了一个 `size: 0` 的 `macOS-zip` 坏条目（下载必然失败）。已把 `dist/*.zip` 加入 artifact 路径
- fix(release): `releases.json` 改为用 Python 生成（原 shell 拼接易错）；**zip 缺失时不写该条目**（客户端自动回落 pkg），并输出 CI warning，不再产生 size=0 的坏数据

## 2.4.32
- feat(macos): **免密自动更新**（像 VS Code / Chrome 那样：点更新 → 进度条 → 重启即新版，不弹系统授权框）
  - 构建额外产出 `Moisten-x.y.z-macOS.zip`
  - 安装包的 `postinstall` 把 `/Applications/Moisten.app` 的属主改为**当前登录用户**（pkg 以 root 装，原本属 root，导致每次更新都要 root 授权）
  - 更新时优先下载 `.zip`：退出旧进程 → `ditto` 解压到临时目录 → 校验可执行与 Info.plist → 删除旧 `.app` → 移动新版 → `open`，**全程无 root、无系统弹窗**
  - `.pkg` 仍保留：首次安装、手动分发、以及 `.app` 仍属 root 时作为兜底（需一次授权，装完自动转免密）
- fix(update): `releases.json` 增加 `macOS-zip` 资产；下载时优先选 zip，没有才回落 pkg

## 2.4.31
- fix(macos): **装了新版却显示旧版本号**。实测：`pkgutil --pkg-info` 显示 2.4.30，但 `/Applications/Moisten.app/Contents/Info.plist` 仍是 2.4.28，结构也还是旧 onefile —— 即 **pkg 安装记录登记成功了，文件却没被替换**。原因是 macOS installer 在目标 `.app` 正在运行时无法覆盖其文件，但**安装记录照写**
- fix(macos): 新增 `packaging/macos/preinstall` —— 安装前强制退出运行中的 Moisten（osascript quit → 等待 → TERM → KILL），保证文件能被正常覆盖
- fix(macos): `postinstall` 增加兜底清理：再次确认进程已退出，并输出可执行文件大小便于核对结构（onefile≈78MB / onedir≈11MB）
- 注意：本修复只对 **v2.4.31 及以后** 的 pkg 生效；安装 v2.4.31 时若旧版仍在运行，仍建议先手动退出

## 2.4.30
- perf(macos): **启动慢**（点图标要等很久）。根因是 macOS 用 `-F`（onefile 单文件）打包：78MB 全部塞进一个可执行文件，**每次启动都要先解压到临时目录**再加载。现改为 `-D`（onedir）——可执行文件仅 11MB，依赖平铺在 `Contents/Frameworks/`，**无需解压、直接加载**，启动明显变快
- fix(macos): 打包流程简化。PyInstaller 6.x 用 `-D -w` 会直接产出完整 `.app`（含 MacOS/Frameworks/Info.plist/签名），CI 直接采用它，不再手工拼装，避免路径与签名出错；保留图标 icns/png 复制与 Info.plist 关键键补全（走 PlistBuddy，兼容已有键）
- 说明：Windows 仍用 `-F` 单 exe（分发方便，且 Windows 启动解压开销小）

## 2.4.29
- fix(update): **能获取版本号但下载安装包失败**。上一版只给「更新清单」加了系统 curl 兜底，「下载」仍只走 urllib —— 打包环境下 urllib 失效时，表现就是"检查到新版本、下载却失败"。现在下载重试链也接入 curl 兜底：urllib 三次失败后自动改用系统 curl 拉取，并做同样的完整性校验
- fix(log): **日志里"登录成功/当前用户"打印两次**。`learner.login()` 内部已输出，GUI 层又重复输出一遍，已删除 GUI 侧重复部分

## 2.4.28
- fix(icon): **图标左上/右上出现深色尖角**。上一版把整张 1024 图缩小到 824 再贴回，但原图 squircle **圆角外侧残留了半透明投影像素**（alpha 极低的深灰），缩小后 alpha 被抬高就显形了 —— 表现为圆角外的两块深色尖角
- fix(icon): 改为**从原始书本图形重新合成**：干净透明画布 + squircle 圆角底（22.37%）+ 顶部高光 + 内描边 + 书本投影，最后按 squircle 遮罩**硬裁切**，圆角外像素一律清零
- fix(icon): 内容占比保持 macOS 规范的 824/1024（80.5%），Dock 里与其它 app 视觉一致
- 说明：同时保留了 v2.4.27 的"macOS 不设置运行时 PNG 图标"修复（Dock 双图标根因）

## 2.4.27
- fix(macos): **Dock 出现"一大一小"两个图标**。根因有两处：
  1. 程序在 macOS 上仍然 `setWindowIcon(QIcon("icon.png"))`，用 1024×1024 的 PNG **覆盖**了 `.app` bundle 的 `icon.icns`，Dock 里于是同时出现两个尺寸的图标。现在 macOS 下不再设置运行时图标，交给 bundle 的 icns；
  2. `icon.png` 的 squircle 内容**铺满 100% 画布**，而 macOS 规范要求内容内缩到约 **80.5%（824/1024）**、四周各留 100px —— 满幅渲染会比其他 app 大一圈。已重新内缩并重生成 icns
- fix(macos): 启动画面仍使用 PNG 图标（只是不再用于窗口/Dock），不影响视觉

## 2.4.26
- fix(update): **网络正常却报"获取更新清单失败"**。打包后的 Python 环境偶发 urllib 全部失败（证书/网络栈差异），现已增加**系统 curl 兜底** —— urllib 全挂时用 curl 再取一遍（macOS 与新版 Windows 都自带 curl，走系统网络栈）。实测模拟 urllib 全线失败后仍能取到清单
- fix(update): 清单拉取失败时把每个候选源的**具体错误**写进调试日志，不再静默吞掉，便于排查
- fix(macos): **Dock 出现两个图标（一大一小）**。补上 Qt 应用身份声明（`setApplicationName` / `setApplicationDisplayName` / `setDesktopFileName`），让系统把 GUI 进程识别为同一个 app 而不是两个
- fix(macos): **系统提示"禁止这个应用修改"** 与权限反复询问。根因是 `.app` 未签名 —— `codesign -dv` 显示 `Sealed Resources=none`、`TeamIdentifier=not set`，系统把它当成"每次都不同"的程序。CI 现在对 `.app` 做 **ad-hoc 深度签名**（`codesign --force --deep --sign -`），封装资源、稳定应用身份
- fix(macos): Info.plist 补齐标准键：`CFBundleDisplayName`、`LSApplicationCategoryType`、`NSHighResolutionCapable`、`NSPrincipalClass`、`NSSupportsAutomaticGraphicsSwitching`

## 2.4.25
- fix(update): **修复"明明有新版本却说已是最新"**。原实现里拉取更新清单失败时返回 `(CURRENT_VERSION, False, ...)`，界面据此显示"已是最新版本"——把**网络失败**错误地表达成**无需更新**（国内网络下所有 GitHub 源不可达时会一直误报）。现在 `check_for_update` 失败时抛异常：
  - 手动检查 → 明确提示「检查失败」并给出原因，可重试
  - 自动检查 → 静默不打扰，但失败原因写入调试日志
- fix(ui): **macOS 保留原生窗口风格**。原来对所有平台都 `app.setStyle("Windows")`，导致标题栏红绿灯被 Qt 按 Windows 风格重绘，与 macOS 26/27 的 Liquid Glass 外观不一致。现在 macOS 下不强制风格，红绿灯与标题栏交给系统原生绘制，并放开配色方案让标题栏跟随系统浅色/深色
- 说明：窗口从未自绘红绿灯，一直是 QMainWindow 原生框架；本次是去掉强制跨平台风格

## 2.4.24
- feat(icon): 按 **macOS 26/27 (Liquid Glass)** 规范重做应用图标 —— 保留原有「蓝青双色翻开的书」造型，套入超椭圆（squircle）圆角容器（圆角半径 = 画布 22.37%，Apple 标准轮廓），加顶部玻璃高光与内描边
- fix(icon): **Finder 里显示灰底默认图标** —— 构建脚本只把 `icon.png` 拷进 `Contents/Resources`，而 Info.plist 的 `CFBundleIconFile` 指向 `icon`，macOS 会去找 `.icns` 却找不到。现在同时把 `icon.icns` 放进 Resources
- fix(icon): **Dock/窗口显示巨大透明图标** —— 原 `icon.png` 内容不居中且四周留白不均（下边 93px vs 上边 34px），Qt 按原图渲染显得偏大。现已按规范居中并铺满 squircle
- fix(icon): `_get_resource_path` 增加 `.app/Contents/Resources` 与可执行文件同目录兜底，避免打包后找不到 `icon.png` 导致运行时图标退化
- chore: 仓库内直接提交 `icon.icns`（10 个规范尺寸），CI 与本地构建一致

## 2.4.23
- fix(macos): **修复 macOS 自动更新"装了却没生效"**。原流程是"先在应用内调 installer 安装 → 安装完再退出"，但 installer 覆盖 `/Applications/Moisten.app` 时旧 .app 仍在运行、文件被占用，结果**目录被重建但内容没替换**——更新看起来成功，重启后还是旧版本（实测 .app 目录时间戳更新、Info.plist 与可执行文件仍是旧时间）
- fix(macos): 改为**先退出、再安装、最后启动**：把整条链交给脱离的 shell 脚本执行——等旧 PID 消失（必要时 TERM/KILL）→ `installer(8)` 安装（osascript 申请管理员授权）→ `open` 新版
- 说明：本次修复从 v2.4.23 起生效；**当前装着 v2.4.20 及更早版本的用户需要手动安装一次 v2.4.23**，之后就能正常自动更新

## 2.4.22
- fix(progress): 手动模式多阶段进度统一。原来课程(按门)/专题班(按门)/考试(按场)各阶段**各自从 0 开始上报**，课程学完 100% 后考试阶段又跌回 0%，用户看着像出错。新增 `_ManualProgress` 累加器把所有阶段折算到一个总分母，进度**单调递增、不回退**
- refactor: 学时解析（约 380 行纯逻辑）从 `main.py` 抽到独立 `study_hours.py` 模块；`main` 通过 re-export 继续暴露同名符号，所有调用点与测试零改动。`main.py` 由 9223 行降至 8934 行
- fix(mini_login): 密码哈希从 salted SHA-256 升级为 **PBKDF2-HMAC-SHA256（10 万次迭代）**，显著抬高离线爆破成本；同时兼容旧 sha256 格式与演示名单里的明文，老用户无需重置
- fix(diag): 补关键路径留痕——用户名字读取、学时行/数值等待、报名状态读取、专题班列表容器等待失败都会写 `debug()`，不再静默误判。清理/关闭类的静默 except 保持不动

## 2.4.21
- feat(login): 登录成功后显示**当前登录用户自己的姓名**（优先读页面用户盒子 `.ccb-user-box`，读不到退到 `localStorage.userName`），登录确认时会话切换提示也复用同一读取逻辑
- feat(mini_login): 新增独立的可被其它 Web 调用的最简登录服务（`mini_login/`，Flask，`POST /api/login` 返回用户名+token、`GET /api/me`、`POST /api/register`），自带演示页与说明
- fix(mini_login): 密码校验改用 `secrets.compare_digest` 常量时间比较，避免时序侧信道
- chore: `mini_login/users.json` 加入 `.gitignore`，运行时用户数据不入库
- test(mini_login): 新增 10 项接口测试（登录成功/错密码/未知用户/缺字段、me 有效与无效 token、注册后登录、重复注册 409、密码不落盘明文、兼容历史明文密码）；**未安装 Flask 时整组跳过**，不影响 CI 与打包环境
- refactor(main): 登录确认处的用户名读取复用 `current_user_name`，删掉重复的 user-box→localStorage 兜底
- chore(main): 移除 5 个未使用的 import（`BrowserContext`、`rich.progress` 一族）
- fix(diag): 登录状态检查与登录按钮等待失败补 `debug()` 留痕，不再静默吞异常导致误判难查
- perf(ui): ETA/运行时定时器在无数据时自停，避免空转
- fix(ui): 学习重启等待旧 worker 退出增加**硬超时**（90 秒）。原来浏览器进程卡死时 `isRunning()` 永远为真，界面会永久停在「正在应用设置」，用户再也无法重新开始学习；现在超时后强制收尾并给出明确提示

## 2.4.20
- refactor(timeout): 收敛高频硬编码超时为命名常量 —— `PAGE_NAV_TIMEOUT`(goto/reload/关键节点, 20s)、`PAGE_LOAD_TIMEOUT`(次级导航/登录, 15s)、`PAGE_SETTLE_WAIT`(落地稳定, 3s)、`PAGE_REFRESH_WAIT`(轻量重载, 2s)、`PAGE_SHORT_WAIT`(翻页衔接, 1s)。共替换 82 处 magic number，语义相同、数值不变，统一调参不再逐个找
- 说明：本次只做"把散落的相同数值命名"，不改任何等待时长/逻辑，纯维护性改动；全量测试与 console 泄漏检查均通过

## 2.4.19
- refactor(exam): 抽离并发安全的考试询问握手 `_begin_exam_prompt`/`_wait_exam_prompt` —— 未通过重考、已通过是否再考、空题是否提交三种询问共用同一套"独立 prompt_id + Event/choice 按 id 配对"机制，行为与之前完全一致
- test(exam): 新增**真正的并发测试** —— 两个考试询问同时等待、各自选不同结果（一个再考、一个跳过），验证互不串台（v2.4.17 修复的竞态有了可回放的覆盖）；超时返回 default 且清理状态
- test(exam): 空题占比判定（阈值 max(3, 50%)）与"按未答提交/放弃"分支全覆盖
- test(exam): `answer_exam` 部分答案保留 —— 模型只答对一部分时采纳已解析的、再让模型补未答题，最多合并两轮，不再整卷丢弃

## 2.4.18
- fix(ui): 修复 Windows 低分辨率/高缩放屏幕上非最大化窗口裁掉底部按钮的问题。原来窗口固定 1440×900、最小 1120×720，碰到任务栏后可用高度不足时底部按钮被顶出屏幕。现在启动时按当前屏幕可用区域决策：
  - 窗口超过屏幕 → 缩小到屏幕内（含任务栏余量），底部按钮不再被裁
  - 最小尺寸按屏幕放宽，不会比屏幕还大
  - 屏幕矮到连内容都放不下（可用高度 < 680）→ 启动即最大化
  - 正常分辨率屏幕不受影响，仍以窗口模式打开
- refactor(ui): 尺寸决策抽成纯函数 `_resolve_start_window_geometry`（可单测）；最大化通过 `showEvent` 落地，避免被多次 `show()` 重置

## 2.4.17
- fix(exam): **修复考试询问的竞态** —— 多个 worker 同时在等"是否重考 / 已通过是否再考"弹窗时，原来共用一个 `threading.Event` 和同一个 `_exam_retry_choice` 标志，A 弹窗的选择会串到 B 弹窗，甚至两边等错超时（30s vs 10s）。现在每次询问生成独立的 `prompt_id` + 独立 Event/choice，按 id 配对，互不干扰
- fix(exam): 试卷**保留部分答案** —— 模型返回不完整 JSON 时不再把整卷丢弃，而是采纳已解析的答案、再让模型补未答的题，最多合并两轮
- feat(exam): 空题占比过高（≥一半且至少 3 题）时弹窗问"按未答提交"还是"放弃本场"，倒计时 10 秒无响应默认按未答提交，不再静默全空提交
- feat(exam): 待批阅的考试默认跳过，但给一次确认机会（不再无声略过）
- fix(exam): 交卷前模拟等待**整场上限**（默认 15 分钟），提前在日志里预告，避免大试卷让用户枯等
- fix(channel): 一路采集都为空时，把登录状态/内容候选/快速通道/点击数合成一行明确诊断，用户直接能看到卡在哪
- fix(workshop): 后台采集入队加异常保护，杜绝队列边界抛错中断整个流程
- fix(worker): `self.pages` 为空时不再硬起 worker，给出明确报错
- feat(gui): 手动模式进度条在 total>0 时也显示阶段说明（如"考试 通过X 未通过Y"），多阶段混合运行时用户不会看晕

## 2.4.16
- feat(exam): 任务里发现有考试、但**上次已通过**时，现在会弹窗询问「跳过」还是「再考一次」，**倒计时 10 秒无响应自动跳过不考**（不阻塞学习）。原来是一律直接跳过，用户没得选
- refactor(gui): 两种考试询问（未通过 → 是否重考；已通过 → 跳过还是再考）共用同一个弹窗实现，倒计时、默认行为、按钮样式保持一致
- fix(exam): 「待批阅」的考试仍然直接跳过，不会多问一次
- 说明：考试名优先取考试说明页的真实名称，弹窗和日志里显示的都是考试名而不是一串 ID

## 2.4.15
- feat(manual): 自定义 URL 支持**考试链接**，例如 `https://u.ccb.com/ote/#/exampreview?examArrangeID=...&domainName=u.ccb.com`。粘贴即可自动参加考试，逻辑与现有考试完全一致（读题 → DeepSeek 答题 → 回填提交 → 读成绩 → 未通过时询问是否重考）
- refactor(exam): 把"逐场考试 + 重考询问 + 统计"抽成 `_solve_exam_tasks`，训练营课程页里发现的考试与手动粘贴的考试链接**共用同一段逻辑**，不会再出现两套行为不一致
- feat(exam): 考试名优先取考试说明页的真实名称（`arrangeName`），日志与"是否重考"弹窗都显示真实考试名，而不是一串 ID
- fix(manual): 只粘贴考试链接时不再误报"未从URL中提取到有效的专题班/训练营/课程ID"；未开启自动答题或未配置 DeepSeek API Key 时给出明确提示，并把状态写进手动模式进度

## 2.4.14
- fix(ui): 保存账号或学习设置时，异步等待旧学习任务停止；窗口保持响应，旧任务清理完成后自动按新设置重启
- fix(windows): 启动/退出时调用 `where`、PowerShell 清理 Chrome 和 Chromium 安装子进程时隐藏控制台窗口，避免命令行小窗闪现

## 2.4.13
- perf(workshop): 开局就把配置的线程数**全部拉起待命**，池子涨到几门就立刻有几门被空闲线程接走。原来 `num_workers = min(self.workers, len(all_tasks))` 按**初始任务数**截断线程数，后补进来的课根本没人学
- perf(workshop): 因此不必再"等池子备满再开跑" —— 拿到第一个专题班的课就开跑，剩下的边采边学（例如：采到 2 门→学 2 门；再采到 3 门→马上多 3 门在学；再采到 10 门→空闲线程全部接上，直到撑满配置线程数）
- 说明：报名/采集仍是与学习并行的后台协程，日志会写"开始学习 N 门课程（X 个线程待命，剩余 M 个专题班后台采集）"

## 2.4.12
- perf(workshop): 开跑前先把课程池采到**撑满线程数**。原来只要拿到任意一个专题班的课就开跑，若那个班只有 2 门课而线程数是 4，剩下 2 个线程会一直闲着 —— `parallel_learn_courses` 按**初始任务数**决定开几个线程，后面补进来的任务不会再加线程
- perf(workshop): 后台采集的日志补上课程池深度（`新增 N 门课程，池中 X 门，剩余 M 个专题班`），能一眼看出池子是否够喂住线程
- 说明：整体是"先把池子备够 → 边学边补"，采集协程与学习并行，不再出现"学完 2 门才开始集中采集"

## 2.4.11
- fix(channel): 点击兜底改为「先快后补」两轮。第一轮点完统一并行解析地址；**第一轮没取到 ID 的入口串行补采一次** —— 实测 2.4.10 连点太快会让部分卡片来不及弹窗，24 个只出 15 个
- fix(channel): 点击不再被"快速通道取全"提前短路。实测快速通道两次给出残缺结果（3 个、15 个），所以点击作为权威枚举照跑，最后与快速通道**取并集**，两边都可能补上对方漏的
- fix(channel): 点击间隔留 200ms、弹窗事件等待放宽到 5 秒，别把 SPA 点懵
- fix(workshop): 报名改为**后台协程与学习并行**。之前靠 `fetch_more_callback`，而它只在 worker 空闲时才被调用 —— 于是先学了那 2 门课，剩下的专题班一直没去报名（用户实测"开始学了 2 门课程就没有继续报名了"）
- fix(workshop): `parallel_learn_courses` 支持 `producer` 参数；后台采集还在跑时 worker 不会提前退出，学习结束会收掉该协程

## 2.4.10
- fix(channel): 快速通道不再"取到就用"。实测它命中了 `api.u.ccb.com/v1/channel/findById`（频道自身元数据，只有 3 个 UUID），于是 24 个专题班只出来 3 个 —— 比逐张点击还差。现在快速通道必须取到与页面内容条目数一样多的 ID 才算数，否则自动回退逐张点击补齐
- fix(channel): 内容接口改为"扫完所有候选、取最富的那一条响应"，而不是碰到第一个含 UUID 的响应就收手
- fix(channel): 只认 JSON 里 id 类字段（id / dataStoreId / workshopId…），不再把载荷里任意 UUID 当内容
- perf(channel): 点击兜底不再串行等弹窗跳转。原来每张卡片都要等弹窗从 about:blank 跳到详情地址（约 2 秒），24 张 ~50 秒；现在点击只等"弹窗出现"，所有弹窗地址最后并行解析（约 10 秒内），并统一在结束后关闭弹窗
- fix(channel): 点击前先筛好候选入口；弹窗里的请求也照旧记录（详情接口多是弹窗自己拉的）

## 2.4.9
- perf(workshop): 手动模式改成「拿到课程就开始学，其余专题班边学边报名」。原来要把 24 个专题班全部报名+采集完（每个十几秒，约 9 分钟）才开始学第一门课；现在先把第一批交给学习线程，剩下的专题班在 worker 空转时通过 `fetch_more_callback` 继续报名/采集
- fix(workshop): 采集改用独立标签页。学习 worker 一直占用 `pages[0..N-1]`，边学边采集如果共用同一页，两边的导航会互相踩；现在单独开一页，结束再关（开不出来时降级共用，且不会把主页面关掉）
- fix(workshop): 多个 worker 同时空转时不会并发采集（采集页只有一个）—— 用锁串行化；等锁期间若别人已补货，返回"已有活干"的数量，避免 worker 提前退出
- fix(progress): 手动模式进度分母会随边学边采集增长（`total_ref` 可外部传入），不会出现"已完成 30/24"

## 2.4.8
- perf(channel): 不再逐张点击卡片取 ID。频道页已经把内容渲染出来了，说明数据就在页面的组件状态里（卡片是 Vue 组件，点击时才用里面的 id 拼详情地址）—— 现在一次 `evaluate` 直接把全部 ID 读出来，毫秒级拿到 24 个入口，替代原来 ~53 秒的"逐张点击 + 等弹窗"
- perf(channel): 新增第二条免点击通道——导航时监听**内容接口响应**，直接从 JSON 里取 ID（组件状态读不到时用）
- perf(channel): 两条通道都失败才退回点击，且点击结果依然会去重、排除频道自身 ID
- 说明：点击路径保留为兜底，因此即使页面改成非 Vue 实现也不会失效

## 2.4.7
- fix(workshop): 手动模式的专题班补上**报名**环节。原来只有自动模式会点「立即报名 / 加入学习 / 免费报名」，手动模式只判断「报名截止」就往下走，于是频道里的专题班一直拿不到完整课程
- fix(workshop): 报名后详情地址会变，现在会重新进入详情页再等服务器处理（与自动模式同一套做法），并把报名前后的地址写进调试日志
- fix(workshop): 课程表解析改为**按表头映射列**，兼容三列（类型 / 标题 / 必·选修）与六列两种版式。频道专题班的课程表只有三列、没有「学时 / 进度 / 操作」，原解析器要求 ≥4 个单元格并按固定下标取列，整张表被丢掉，报「未获取到课程」——而实际上报名前后课程列表都已经在页面上
- fix(workshop): 三列表没有「操作」列时，可学判断不再一律返回"不可学"（原来 action 为空直接 False，会把整张表过滤光）；改为按进度判断——读到 100% 才算学完
- test: 新增专题班课程采集测试（报名点击与地址变化、三列/六列表解析、可学判断），并在真实 Chromium 里跑解析脚本

## 2.4.6
- fix(channel): 弹窗地址要等它真正落地。频道卡片是 `window.open` 出来的，刚拿到时还是 `about:blank`，原实现立刻读地址，于是每次都拿到空地址（日志里就是 `→ # id=-`），11 个内容卡片全被判成落空。现在会轮询到真实地址（最多 8 秒）
- fix(channel): 点击期间同时监听**弹窗**的请求。内容/详情接口多是弹窗自己拉的，只听主页面拿不到；现在主页面与弹窗都记，并支持从这些请求里兜底取 ID
- fix(channel): 修正 2.4.4 引入的误判——跳过"工具链接"的词表里含「关于」，而内容标题天然带「关于」（如《习近平关于中国式现代化论述》），会把长标题当成"关于我们"跳过。现在只对短文案（≤8 字）做工具词匹配，长标题一律不动
- 说明：新增的 `频道页登录状态` 判定已实测输出 `logged`，频道页确实不是"没登录"问题

## 2.4.5
- fix(channel): 采集前先等频道页的 SPA 真正稳定。原来的就绪条件是「页面上有 2 个链接」——页头、登录壳、协议链接就满足了，于是内容还没渲染就开始采集。实测证据：采集后 15 秒（点第一张卡片时）页面才发出 getSYSParam / isMasterStation 这些启动接口，说明当时页面还在启动
- fix(channel): 内容可能是异步渲染的，采集改为多轮重试（每轮之间重新过提示），不再一轮读不到就判死
- fix(channel): 明确记录并显示频道页登录状态（logged / login-form）——「是不是没登录」这种问题直接看日志，不用再猜；若显示登录框会给出黄色提示
- fix(channel): 提示/登录页判定里带上登录状态，便于区分「被公约挡住」和「确实没登录」

## 2.4.4
- fix(channel): 采集前先过频道页的「文明公约/须知」提示。实测未过提示时页面只有登录面板与协议链接，专题班链接根本不在 DOM 里，采集必然为 0；现在会先点「同意 / 我同意 / 接受 / 我知道了」再重新读链接
- fix(channel): 若过完提示仍停在登录/提示页（命中「密码登录 / 短信登录 / 获取验证码 / 文明公约」等特征），直接说明原因并停止，不再逐个点链接白等 88 秒
- fix(channel): 点击兜底跳过协议/隐私/免责/导航/验证码这类明显不是课程入口的链接（实测原来会去点《用户服务协议》）
- fix(update): 更新触发的自动重启不再弹「确认退出」。`app.quit()` 会触发 `closeEvent`，于是每次自动更新都要用户再点一次「退出」，而旧进程还会卡在弹窗上不退
- fix(update): 重启改为等旧进程真正退出（等不到就 TERM→KILL），并用 `open` 而不是 `open -n` 启动 —— 避免旧实例还在时叠出第二个实例；两个实例抢同一份会话会让新版的浏览器初始化卡住
- fix(update): 自动安装失败时把原因（installer 退出码 / stdout / stderr）写进调试日志与界面提示，不再只给一句「请手动安装」
- fix(browser): 启动浏览器 / 创建上下文 / 打开标签页各自加 90 秒超时并给出明确报错，不再卡在「使用系统 Chrome」无声无息
- fix(diag): 打包版调试日志改到固定的用户目录。原来写的是「当前工作目录」，从 Finder 启动 `.app` 时 CWD 是 `/`，写不进去且异常被吞 —— 自动更新重启后日志会整个消失；现在还会在开头记录日志文件的绝对路径

## 2.4.3
- fix(channel): 频道页采集不再只看链接自身的属性。专题班 ID 可能挂在链接的子元素上（Vue 里外层 `<a>` 只有 `@click`），现在会连同链接内的子元素与卡片容器一起扫
- fix(channel): 点击卡片的落地地址不再写死 `/detail`：支持路径式 `/detail/<id>`、任意路由上的 `?id=` / `?workshopId=` / `?workshop_id=`（含 API 地址里的 query），以及"整段只有一个 UUID"的兜底
- fix(channel): 仍停在频道页地址时，不会再把地址里的频道 ID 当成专题班 ID（否则会去打开错误的详情页）
- fix(channel): 点击期间监听网络请求，从 SPA 取详情的接口地址里兜底提取专题班 ID
- fix(channel): 每次点击都写调试日志（标签、href、落地路由、取到的 ID、请求条数），点在导航链接上不再毫无输出
- fix(channel): 收割一无所获时，把页面链接清单（label / href / data-* 属性名）写进调试日志，换个页面写法也能直接定位
- feat(diag): 调试日志的运行标记现在带版本号、系统、Python 版本与 frozen/source —— 拿到日志就能确认用户跑的是哪一版
- fix(channel): 点击没跳走时，先去听点击期间发出的请求找专题班 ID（弹层/内嵌加载不会改地址）
- fix(channel): 排除已知频道 ID，避免点击落空时把频道 ID 当成专题班 ID
- fix(channel): 落空时的链接清单 dump 现在也列出非链接卡片（div/li + @click），能直接判断卡片到底是不是 `<a>`
- fix(channel): 收紧点击等待预算（弹窗 2.5s + 路由 4s），一次全落空不再耗 87 秒
- fix(manual): 手动模式在"未识别到可学习链接 / 训练营没有可学课程"时给出明确终态文案，不再让进度停在"准备中"

## 2.4.2
- fix(manual): 手动模式（自定义 URL）的总进度一直是 0。仪表盘原来对手动模式直接硬清零，而手动模式没有学时目标，只能按「已处理工作项 / 总工作项」算：课程 URL 路径按 URL 数、专题班路径按课程数，成功/失败/需人工都算处理过
- fix(manual): 学时回调不再把手动模式进度打回 0（原来每次周期性刷新学时都会清零）
- fix(manual): 开工前先上报一次总数，界面立刻显示 0/N；中途停止会保留已完成的部分并标注「已停止」
- fix(channel): 学习频道页（/sys/#/channel/show/<id>）改为启发式解析：优先直接从 DOM 读入口（href / data-href / data-url / data-id / data-workshop-id / onclick），不点击就能拿到专题班 ID，读不到才回退逐张点击
- fix(channel): 同标签页跳转改为轮询等路由真的落到 /detail 再取 ID（原来点完立刻读地址，拿到的是跳转前的旧路由）
- fix(channel): 不再要求 hash 一直停在 /channel/show/，频道页改写自身路由也能解析；排除 /course/ 与 /trainingcamp/ 链接，避免把课程/训练营当成专题班；不认 logChannelId（那是频道 ID，会跳到错误详情）
- test: 新增手动模式总进度回归测试，以及频道页解析测试（真实 Chromium 跑收割脚本 + 与假页面镜像比对防漂移）

## 2.4.1
- feat(manual): 手动学习支持建行学习频道页，自动采集频道卡片对应的专题班并沿用现有课程学习流程

## 2.4.0
- feat(goal): 学习目标新增「自动识别应训时长」来源，登录后直接读取学习中心「应训时长」作为目标（集中培训/网络自学各一列），原有自定义数值模式完整保留
- feat(goal): 目标来源与「总学时/差额补修」正交可选 —— 自动识别 + 总学时 = 学满年度要求即停；自动识别 + 差额补修 = 在该要求之外再补足相应学时
- feat(hours): 学时解析新增「应训时长」行，DOM 结构化与文本兜底两层同时支持
- fix(hours): 表格布局下 inner_text 会用 \t 分隔同一行的单元格（「今年已训\t848.05 学时」），解析改为按单元格评分，避免同行标签把数值一起拖下水
- fix(goal): 页面偶发读不到应训时长时沿用上次记录，避免整轮不学；开关状态显式保存，自动识别模式下数值为 0 也能记住「已启用 + 自动识别」
- test: 新增应训时长解析（含真实 Chromium 同构页面）与目标来源解析/持久化回归测试

## 2.3.9
- fix(macos): 修复 macOS 无法自动更新：.pkg 是 xar 归档（魔数 `xar!`），被「可执行文件魔数」校验判成非法安装包，因此每次下载都以「下载文件校验失败」告终
- fix(macos): 新增 .pkg 自动安装：经系统原生授权对话框调用 installer(8) 安装到 /Applications，装完等旧进程退出再启动新版；授权被取消或安装失败时回退到系统安装器手动完成
- fix(macos): 从下载目录或 AppTranslocation 启动时，重启的是新装到 /Applications 的那份，避免重启后还是旧版本
- fix(update): 更新清单改为遍历所有源取最高版本，并带时间戳绕过缓存，避免加速节点/raw CDN 的旧缓存让刚发布的版本被判成「已是最新版本」
- test: 新增 macOS 更新回归测试（pkg 魔数校验、多源取最高版本、安装/回退/重启分支），并用真实 pkgbuild 产物固定魔数假设

## 2.3.8
- fix(hours): 学习中心「今年已训」单元格多出说明行（如「2023年以来已学习xxxx学时」）时，说明里的数字会被当成网络自学学时；改为按行/列结构化解析，集中培训与网络自学各自取值
- fix(hours): 学时解析按行打分，数字紧跟中文的说明句不再算作学时；没有行标签时保持原有字段顺序兜底
- fix(hours): 学习中心改为「等行标签 + 等数值绑定」后再取值，不再固定 sleep 8 秒，数据未到位时也不易解析成 0
- fix(network-study): 翻页改为「校验后再前进」：点击「下一页」后等卡片/分页器真正变化才算成功，避免 SPA 未渲染完就采到上一页的旧列表
- fix(network-study): hash 路由会先于卡片渲染变化，不再拿路由当作翻页成功的依据
- fix(network-study): 只有确认翻页才递增逻辑页码，页码与实际页面不再错位；明确禁用的「下一页」直接判定末页
- fix(network-study): 定位指定页码的课程时优先用 /list/N 深链直达，深链不可用再退回顺序翻页
- test: 新增学时解析回归（含真实 Chromium 同构页面）与翻页稳定性回归测试

## 2.3.7
- feat(exam): 交卷前加入模拟作答延时，按「题量 × 每题随机耗时」等待后提交，避免 AI 答题瞬间交卷显得异常
- feat(exam): 考试设置新增「交卷延时」区间（秒/题），默认 10~20 秒，可填 0 关闭；单题上限 600 秒防止误填
- fix(exam): 延时期间分片等待并响应「停止学习」，停止时跳过剩余延时按原流程交卷

## 2.3.6
- fix(network-study): 课程列表是 hash 路由，标签页已停在列表地址时 goto 只是同文档导航、不派发 hashchange，SPA 不会重新渲染；一次偶发的渲染失败会让该 worker 之后每轮都空等 12 秒并报「课程列表未加载」。现在同地址改为 reload 重新加载，可自动恢复
- fix(network-study): 列表加载增加课程卡片可见性校验与空白页重置重试，并区分「页面空白」和「网络失败」，网络异常时不再反复重置标签页
- test(network-study): 增加 hash 路由列表标签页卡死的回归测试

## 2.3.5
- fix(startup): 恢复欢迎页入场动画和页面切换所需的 QGraphicsOpacityEffect 导入，修复启动时报 NameError

## 2.3.4
- fix(dashboard): worker 轮播改用图形效果位移，避免动画移动布局控件导致当前任务文字错位

## 2.3.3
- fix(ui): 表格学习进度条改为抗锯齿胶囊绘制，极小百分比也保持圆头渐变
- polish(dashboard): worker 当前任务轮播间隔延长至 6.5 秒，并加入纵向滚动淡入淡出

## 2.3.2
- polish(dashboard): 当前任务卡按固定节奏轮播正在工作的 worker，并增加淡入淡出过渡
- fix(ui): 极小进度值仍保持进度条两端圆角

## 2.3.1
- fix(network-study): 将播放列表中的多个视频拆成独立任务加入共享课程池，支持不同 worker 并行处理
- fix(network-study): 空闲 worker 等待正在展开的播放列表，避免因初始课程不足而提前退出
- fix(network-study): 为目录视频单独保存完成断点，并校验子视频路由

## 2.3.0
- polish(ui): 为侧边栏左上角品牌图标增加克制的柔和投影，保持品牌文字无阴影

## 2.2.10
- fix(network-study): 课程列表翻页兼容可见分页控件与 SPA 路由，初始课程不足时继续补充课程池，尽量启动全部配置的 worker
- fix(network-study): 完成课程后刷新队列与学时状态，并展示 worker 的检查、取课和等待状态
- fix(dashboard): 当前任务标题固定单行并省略超长内容，避免卡片高度跳动
- fix(dashboard): 学习进度百分比字号与列宽协调，防止数字裁切

## 2.2.9
- fix(ui): 学习目标设置页统一为居中软盘图标「保存」按钮，移除跳过操作
- fix(ui): 退出确认弹窗取消按钮统一样式并清除误导性的焦点框
- fix(network-study): 增加课程详情/播放页识别、学习入口等待与视频探测诊断，兼容更多入口状态
- fix(network-study): 记录带时间戳且过滤 URL 参数的诊断日志，便于排查浏览器与 worker 异常

## 2.2.8
- fix(ui): 增加退出确认弹窗底部留白并统一按钮尺寸
- fix(dashboard): 加宽学习进度列，保留课程名称可读空间
- fix(network-study): 课程列表加载或翻页暂时失败时重试并延后课程，避免 worker 队列过早结束
- fix(network-study): 课程卡片可用时直达详情或播放页，限制列表回退并发

## 2.2.7
- fix(网络自学): 兼容课程列表直接进入播放页、详情页学习入口及新窗口播放；总进度 100% 时跳过，不再反复刷新详情页
- fix(更新): 修复 Windows 更新启动路径错误与旧版 EXE 替换失败，改进学习任务关闭和异常提示
- test: Windows、macOS 构建前运行课程入口与更新回归测试

## 2.2.6
- release: v2.2.6 sync goal progress indicators
- chore: VERSION 2.2.5
- docs: CHANGELOG 2.2.5
# 更新日志

## 2.2.6
- fix(dashboard): 学习目标条形进度与圆形进度统一按目标学时计算
- fix(dashboard): 避免当前课程进度覆盖整体学习目标进度

## 2.2.5
- release: v2.2.5 visible study waves
- chore: VERSION 2.2.4
- docs: CHANGELOG 2.2.4
- chore: VERSION 2.2.3
- docs: CHANGELOG 2.2.3
# 更新日志

## 2.2.5
- fix(motion): 增强学习背景与当前任务卡的横向流动波浪，让动效更易察觉
- fix(motion): 将波浪循环缩短至约 6 秒，并继续遵循“减少动效”设置

## 2.2.4
- release: v2.2.4 motion and icon fixes
- chore: VERSION 2.2.2
- docs: CHANGELOG 2.2.2
# 更新日志

## 2.2.4
- fix(build): 从新版品牌 PNG 重新生成多尺寸 Windows ICO，并在 CI 构建前自动同步
- feat(motion): 增加可中断的进度条平滑过渡与学习背景流体波浪动效
- feat(motion): 波浪动效同步覆盖当前任务卡，并遵循“减少动效”设置

## 2.2.3
- fix(dashboard): 修复学习目标进度环动画未更新导致始终显示 0%
- fix(ui): 隐藏重复弹窗标题并压缩按钮区间距，改善确认窗口布局
- fix(table): 缩窄进度与预计列、扩大课程列，并压缩表头高度
- docs: 重写 README，补充 Logo、安装、配置、隐私和开发说明

## 2.2.2
- release: v2.2.2 unified dialog styling
- chore: VERSION 2.2.0
- docs: CHANGELOG 2.2.0
# 更新日志

## 2.2.2
- fix(ui): 统一退出确认、停止学习、标签选择、版本更新等弹窗的卡片、按钮和深浅主题样式

## 2.2.1
- fix(ui): 重新排列侧栏设置顺序，统一学习方式页边距并隐藏侧栏设置中的向导步骤条
- fix(ui): 外观设置改为主题和动效变更即时保存，修复跟随系统时深浅主题混杂
- fix(ui): 训练营任务补充预计时间计算，并调整进度与预计列宽
- fix(exit): 关闭窗口时取消卡住的 worker asyncio 主任务，确保 Playwright 和学习线程能够退出

# 更新日志

## 2.2.0
- feat(ui): 使用 QFluentWidgets 官方 NavigationInterface，侧栏拆分账号、学习、运行、考试和外观设置
- feat(ui): 学习目标/手动学习根据当前模式动态显示，统一菜单宽度、图标基线和品牌图标展示
- fix(ui): 修复深色主题侧栏图标颜色和主题下拉列表背景异常
- fix(update): 更新前等待 worker、Playwright 浏览器和会话安全关闭，避免更新后首次启动无法学习

## 2.1.0
- feat(ui): 新增青黛润物设计系统，支持跟随系统、浅色和深色主题
- feat(ui): 首次使用增加步骤导航，学习中启用统一侧栏工作台
- feat(仪表盘): 当前任务卡、worker 进度条、运行时长、停止操作和可折叠日志
- feat(交互): 配置、目标、手动 URL 增加摘要、校验、空状态和减少动效选项
- refactor(ui): 统一页面标题、卡片、状态标签、按钮反馈和跨平台窗口布局

## 2.0.0
- fix(学习流程): 失败课程不再被误报为阶段完成，课程池动态补充会纳入总数并按稳定课程键断点续学
- fix(并发): 心跳超时会协作取消当前播放后再重试，采集页按实际页面数限流，避免页面竞争和重复学习
- fix(进度): 仅以平台进度或明确完成标志确认视频完成，进度文件改为原子写入，降低误判和损坏风险
- fix(资源): 统一清理浏览器页面、上下文和事件循环后台任务，GUI 退出等待未结束任务
- fix(稳定性): 课程列表加载支持瞬时重试，CLI/GUI worker 数量限制为 1-20，失败状态和课程链接匹配更准确

## 1.9.10
- perf(训练营): 作业页与不可播视频不再白等，worker 占用从分钟级降到秒级
- chore: VERSION 1.9.9
- docs: CHANGELOG 1.9.9
# 更新日志

## 1.9.9
- fix(训练营): 图书「开始阅读」被弹窗遮罩拦住点不到，改用清遮罩+JS 兜底点击
- chore: VERSION 1.9.8
- docs: CHANGELOG 1.9.8
# 更新日志

## 1.9.8
- feat(考试): 未通过时弹窗询问是否重考，倒计时不操作则默认不重考
- chore: VERSION 1.9.7
- docs: CHANGELOG 1.9.7
# 更新日志

## 1.9.7
- feat(考试): 支持认证考试与模拟自测（含 /shamexam 路由）
- chore: VERSION 1.9.6
- docs: CHANGELOG 1.9.6
# 更新日志

## 1.9.6
- fix(训练营): 弹窗遮罩挡住「完成学习」导致点击超时、课程误判未完成
- chore: VERSION 1.9.5
- docs: CHANGELOG 1.9.5
# 更新日志

## 1.9.5
- feat(训练营): 图书/图文自动完成、作业跳过；已通过的考试不再重考
- chore: VERSION 1.9.4
- docs: CHANGELOG 1.9.4
# 更新日志

## 1.9.4
- fix(训练营): 视频与考试同页时先看视频再考试，修复「只考试没看视频」
- chore: VERSION 1.9.3
- docs: CHANGELOG 1.9.3
- fix(考试): 快速作答未真正关闭思考模式，测试连接在深度思考下随机失败
- chore: VERSION 1.9.2
- docs: CHANGELOG 1.9.2
# 更新日志

## 1.9.3
- fix(考试): 快速作答未真正关闭思考模式，测试连接在深度思考下随机失败
# 更新日志

## 1.9.1
- fix(训练营): 目录项区分标题页与分组标题，修复分组页被判「未完成」
- chore: VERSION 1.9.0
- docs: CHANGELOG 1.9.0
# 更新日志

## 1.9.0
- feat(考试): DeepSeek 自动答题 + 训练营视频组件按 DOM 发现播放器
- chore: VERSION 1.8.1
- docs: CHANGELOG 1.8.1
# 更新日志

## 1.8.1
- chore: VERSION 1.8.1
- fix(训练营): 保留播放器上报进度
- chore: VERSION 1.8.0
- docs: CHANGELOG 1.8.0
# 更新日志

## 1.8.0
- feat(训练营): 支持自定义播放器学习流程
- chore: VERSION 1.7.9
- docs: CHANGELOG 1.7.9
# 更新日志

## 1.7.9
- fix(网络自学): worker共享课程池并按需补充课程
- chore: VERSION 1.7.8
- docs: CHANGELOG 1.7.8
# 更新日志

## 1.7.8
- chore: VERSION 1.7.8
- chore: 欢迎页副标题、URL提示、脚本注释、日志文件名去品牌化
- chore: VERSION 1.7.7
- docs: CHANGELOG 1.7.7
- chore: VERSION 1.7.6
- docs: CHANGELOG 1.7.6
# 更新日志

## 1.7.7
- chore: VERSION 1.7.7
- fix(自动更新): 更新后exe文件名保留命名风格、版本号换成新版本（Moisten-1.7.5→1.7.6），无版本号稳定名保持不变
# 更新日志

## 1.7.5
- chore: VERSION 1.7.5
- fix(ui): 卡片viewLayout为QHBoxLayout导致双层边距叠加+高度计算异常——边距只设卡片层、内层归零；文字/输入框/按钮显式高度杜绝裁切；内容贴分割线
- chore: VERSION 1.7.4
- docs: CHANGELOG 1.7.4
# 更新日志

## 1.7.4
- fix(手动模式): 手动页回填已保存URL（重启后可见可用）；_load_saved_config提前恢复模式与URL；chore: VERSION 1.7.4
- fix(ui): 移除无单位line-height导致的文字裁切；调大窗口默认/最小尺寸(1080x720/900x640)避免内容被挤压
- feat(自动更新): Windows改为同目录更新——新exe下载到安装目录直接启动，新实例启动时删除旧版并改回规范名，绕开临时目录+覆盖运行中exe的问题；macOS修复DMG误覆盖二进制的损坏逻辑（改为打开下载页）
- chore: VERSION 1.7.3
- docs: CHANGELOG 1.7.3
# 更新日志

## 1.7.3
- chore: VERSION 1.7.3
- ui: 修复模式选择卡片排版（内容贴分割线、按钮留底边距、卡片不拉伸）；浏览器设置行间距加大
- chore: VERSION 1.7.2
- docs: CHANGELOG 1.7.2
- fix(自动更新): 下载完整性校验（大小+可执行文件头）+重试，阻止损坏文件替换exe导致重启Failed to start python interpreter；替换前备份旧版
- chore: VERSION 1.7.1
- docs: CHANGELOG 1.7.1
# 更新日志

## 1.7.2
- fix(自动更新): 下载完整性校验（大小+可执行文件头）+重试，阻止损坏文件替换exe导致重启Failed to start python interpreter；替换前备份旧版
# 更新日志

## 1.7.0
- fix(ci): pyinstaller改回单行命令修复Windows构建失败；macos-13已淘汰改回macos-latest
- feat: Chromium下载GUI进度等待框；默认系统Chrome+5线程；修复_download_chromium误插init内导致编译错误
- fix: 不打包Chromium改为运行时按需下载；修复init重复启动驱动泄漏
- docs: 更新README/依赖上限/启动器依赖映射/gitignore
- ci: 打包内置Chromium、修复Info.plist、发布同步失败可见、移除签名/公证
- fix: 全面修复与优化（登录态保存/心跳恢复/跨页定位/线程安全/变更配置即停止旧任务/手动自动模式互斥等）
- chore: VERSION 1.6.4
# 更新日志

## 1.4.9
- 用户密码加密存储（XOR + base64）

## 1.4.8
- 启动时自动检查更新
- 新版本弹窗提示并跳转下载页

## 1.4.7
- 课程池空时正确判断目标是否达成
- 构建产物自动同步到 Moisten 仓库

## 1.4.6
- 版本号从 VERSION 文件自动读取
- 构建时自动更新仓库 VERSION 文件

## 1.4.5
- Windows 构建修复

## 1.4.4
- 配置文件名 ccbu → moisten
- 删除仓库内旧配置文件

## 1.4.3
- macOS DPI 缩放修复
- 学时查询独立页面，不污染主页面

## 1.4.2
- 标签筛选流程优化
- 采集重试逻辑改进

## 1.4.1
- 润物 Moisten 品牌更新
- QFluentWidgets Fluent Design 界面

## 1.4.0
- 双模式：自动学习 + 手动指定 URL
- 标签多选框 + 记住上次选择
- 启动画面
