# 固定 60° 屏幕支架草案

本次归档保留本地 2026-11-23 草案的 STEP、四张预览图和原始检查报告。屏幕背架是独立打印件，连接 B 托板后侧既有孔位。屏幕、插头和线缆使用规划包络，尚未完成实物试装、打印强度和人体工学验证。

## 文件

| 文件 | 用途 |
|---|---|
| [支架单件 STEP](exports/screen_addon_60deg_DRAFT.step) | 单一实体，打印坐标最低点 Z = 0，约 132 × 82.78 × 41.90 mm |
| [屏幕安装整机 STEP](step/standing_device_with_screen_DRAFT.step) | 13 个顶层对象，包含原整机、背架、屏幕及接头/线缆参考 |
| [生成输入整机 STEP](step/standing_device_with_rtk_v6_metal.step) | 生成脚本所需的 8 对象基础装配，保留原始字节 |
| [整机安装预览](renders/screen_addon_60deg_draft.png) | 整体布局 |
| [背架与接口细节](renders/screen_addon_60deg_detail.png) | 固定、接线和握持避让 |
| [滑动行程检查图](renders/screen_addon_slide_clearance.png) | M3 滑轨与既有耳板的投影关系 |
| [正交侧视图](renders/screen_addon_side_view.png) | 侧面安装姿态及局部放大 |
| [原始检查报告](reports/screen_addon_20261123_draft.json) | 尺寸、间隙、安装顺序、输入和输出 SHA-256 |
| [几何与预览生成脚本](scripts/preview_screen_addon.py) | 生成两个 STEP、三张预览和检查报告 |
| [侧视图生成脚本](scripts/render_screen_addon_side.py) | 从整机 STEP 与报告生成第四张预览 |

## 尺寸和安装

- 屏幕参考外形 164 × 101 × 8 mm，质量假设 200 g；屏幕面相对托板固定倾斜 60°。
- 屏幕 M4 安装槽为 4.5 × 7 mm，标称横向孔距 74 mm，可覆盖约 71～77 mm 孔距。
- 左右各一条 3.6 × 25 mm 长槽，每槽两颗 M3 螺丝和外径 8 mm 垫片；既有孔轴 X = ±59 mm，Y = −35 / −25 mm。
- 安装脚厚 4 mm，默认位置向外可调 10 mm、向内可调 2 mm；左右同步移动后拧紧。螺丝长度须按实际有效啮合深度选取，滑轨经过的其他孔位不得保留凸起螺丝头。
- 先连接雷达配对插头，再将屏幕固定到背架，最后安装并锁紧背架、连接屏幕上端中央 Type-C 与板卡后侧接口。

原检查报告记录了既有零件、相机规划包络、握持区、M3 工具通道，以及雷达 0° / 20° / 40° 倾转和线缆的检查。当前布局沿用输入装配的 RTK 朝向，未集成 UWB 装配方案。报告中的接口位置、线材弯曲及接头外形仍需实物核对。

## 复现

在仓库根目录使用 Python 环境安装 [requirements_rtk.txt](requirements_rtk.txt) 中的依赖，然后运行：

```powershell
python scripts/preview_screen_addon.py
python scripts/render_screen_addon_side.py
```

屏幕脚本仅依赖仓库已有 `bracket.rtk_geometry`、上述输入整机和列出的 Python 包。所需几何辅助函数已随屏幕脚本收录，参数和运算保持原草案一致。

首次命令会覆盖两个草案 STEP、三张预览及 JSON 报告；第二条命令读取前一步输出并更新侧视图。STEP 导出头和生成环境可能使再次导出的字节哈希变化。原报告的 `source_sha256` 记录草案生成时本地所有受保护 STEP，复现的必要装配输入为本页列出的金属版整机；其他条目属于当时目录的保护检查清单。
