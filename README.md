# Suzerain 4.0.0 macOS 简体中文汉化补丁迁移构建器

面向 **《Suzerain（宗主国）》macOS Steam 版（`4.0.0.2.220`，Unity `6000.3.27f2` IL2CPP）** 的简体中文补丁迁移与构建工具。

> **重要来源声明与致谢**  
> 本项目的旧版 3.1.0 macOS 汉化译文来源于百度贴吧分享帖：`https://tieba.baidu.com/p/10210128341`（原 3.1.0 macOS 包内同时注明基于 `@虾饺面z` 在 `https://tieba.baidu.com/p/10208533522` 的分享制作）。  
> **本项目在其基础上进行了以下新增与适配开发：**
> 1. **4.0.0.2.220 资产结构迁移**：由于 Suzerain 4.0.0 将旧版庞大的 `MonoBehaviour` 数据库与 `EntityTextAssets` 重构拆分为了 2,840 个哈希命名的 Addressables `.bundle` 与 93 个 JSON `TextAsset`，本项目按 `Articy Id` / `Entity Id` / 资产名称实现精确迁移。
> 2. **全场景 UI（`locaId` + `TMP_Text`）简体中文翻译**：新增 `ui_translations_zh_cn.json`（285 条 UI 词典），完整覆盖 `MainMenu`、`Sordland`、`Rizia`、`Stories_NeutralLens` 四个场景的 `Loca` 组件与 `TMP_Text` 组件，解决仅替换数据库后主菜单及界面仍显示英文的问题。
> 3. **安全备份、一键还原与逐包校验**：提供 `install_patch.sh`、`restore_original.sh` 与 `verify_patch.py`，安装前自动备份原版 4.0 资源、校验对象数量与中文写入结果，不修改游戏主程序及存档。

## 实机效果展示（macOS 4.0.0.2.220）

| 主菜单 | 序章剧情与时间线 |
| :---: | :---: |
| ![主菜单](docs/images/main-menu-zh.jpg) | ![序章剧情](docs/images/prologue-zh.jpg) |

## 迁移内容统计（针对 4.0.0.2.220）
- **核心数据库（`6a3ab0140c3b400647df52886c717f4a.bundle`）**：
  - 对话正文与选项：**128,925 / 142,341（90.6%）**（含 128,836 条对话正文、16,312 条对话选项）
  - 角色名称与头衔：98 位角色
  - 故事选择页（`StoryPackDetails` & `_StoryPacks`）：**100%** 汉化（含索德兰、里齐亚、中立视角）
  - 资料库/法案/决策/新闻/报告/法典/日志/地图标记等：完整覆盖 54+ 类数据表（`BillData` **100%**、`NewsData` **100%**、`DecisionData` **100%**、`CodexEntryData` **100%**、`JournalEntryData` **100%**、`MapTokenData` **100%**、`TimelineElementData` **100%**、`ReportData` **99.4%**）
- **战争模块（22 个 War 资产包）**：单位名称与描述、城市信息
- **全场景 UI 与制作人员署名（4 个场景包）**：`MainMenu`、`Sordland`、`Rizia`、`Stories_NeutralLens` 的全部 `locaId` 与 `TMP_Text`，并在 `Credits` 中保留官方名单同时注明本社区开源项目地址
- **IL2CPP v39 程序内字面量（`global-metadata.dat`）**：等长无损汉化 16 处关键界面与设置选项（`全屏`、`窗口化`、`无边框`、`开`、`关`、`关闭`、`开始故事`、`未拥有`、`购买`、`全部故事包`、`前往商店购买此物品。`、`未知`、`未解锁`、`选项`、`成就已解锁！`）
- **字体说明**：4.0.0.2.220 原版 `resources.assets` 中的 `TMP_Settings` 已内置 `NotoSerifSC-Regular SDF` 作为全局回退字体，无需额外替换字体。

## 使用方法

### 方法一：直接下载 Release 成品一键安装（推荐）
无需配置 Python 环境，开箱即用：
1. 前往本仓库 **Releases** 页面下载 `Suzerain_4.0.0.2.220_Mac_CN_Patch_v1.0.0.zip`（可配合 `SHA256SUMS.txt` 校验完整性）。
2. 完全退出游戏，解压压缩包后在终端进入解压目录并运行：
   ```bash
   chmod +x install_patch.sh restore_original.sh
   ./install_patch.sh
   ```
   脚本会自动备份原版文件至 `~/Library/Application Support/Steam/steamapps/common/Suzerain/_patch_backup_4.0.0.2.220`，再安装 27 个 `.bundle` 与 `global-metadata.dat`。
3. 如需还原英文原版，执行：
   ```bash
   ./restore_original.sh
   ```
   或在 Steam 中对《宗主国》执行“验证游戏文件的完整性”。

### 方法二：从源码自行构建（开发者/高级用户）

#### 1. 准备环境
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

#### 2. 构建 4.0.0 汉化补丁
```bash
python build_4_0_patch.py \
  --old-patch ~/Downloads/StandaloneOSX \
  --game-data "$HOME/Library/Application Support/Steam/steamapps/common/Suzerain/SuzerainMac.app/Contents/Resources/Data" \
  --out ./out
```

#### 3. 备份并安装到游戏
将 `scripts/install_patch.sh` 与 `scripts/restore_original.sh` 复制到 `./out`（或直接运行）：
```bash
cp scripts/install_patch.sh scripts/restore_original.sh ./out/
chmod +x ./out/install_patch.sh ./out/restore_original.sh
./out/install_patch.sh
python verify_patch.py
```

#### 4. 还原英文原版
```bash
./out/restore_original.sh
```
或在 Steam 中对《宗主国》执行“验证游戏文件的完整性”。

## 已知限制
- `4.0.0.2.220` 相对于 `3.1.0` 新增的剧情对话及部分新数据库条目在旧补丁中暂无对应译文，这些部分会保持原版英文显示，不影响游戏运行与存档。
