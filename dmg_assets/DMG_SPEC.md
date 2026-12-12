# Moisten 安装盘

在仓库根目录运行 `swift dmg_assets/Installer.swift` 可重新绘制两张背景。逻辑尺寸为 680 × 412 pt，普通屏与 Retina 分别使用 680 × 412 和 1360 × 824 px。两张 PNG 交给 dmgbuild 合成一张多分辨率 TIFF，窗口无工具栏。标题、蓝青粒子和方向提示由 AppKit 绘制，图标和本地化名称交给 Finder。

| 对象 | 横坐标 | 纵坐标 |
|---|---:|---:|
| Moisten.app | 170 | 215 |
| 箭头中心 | 340 | 215 |
| Applications 软链接 | 510 | 215 |

图标宽高为 104 pt，底板留出本地化名称空间。修改画布后同步更新 `installer.py` 并运行回归测试。

安装 `dmgbuild==1.6.5` 后，在仓库根目录运行 `bash native/Engine/package_dmg.sh` 打包已有的 `dist/Moisten.app`。脚本以只读方式挂载成品，检查 Finder 布局、背景、应用签名和链接后卸载。任何检查失败都会阻止发布。
