# Terrarium:tModLoader agent-in-the-loop 开发闭环

## 背景

每次改代码都要手动在游戏里 Build + Reload,再重进世界,agent 也看不到运行效果。Terrarium 做成"在线评测"式流程:agent 改完代码后执行一条命令,自动编译,用专用角色和世界启动游戏,跑指定测试场景,把截图、GIF、日志和结构化结果存到本地。agent 读取结果后继续修改。

## 已确认的决策

- 项目名:**Terrarium**(mod名称TerrariumCore)。
- Mod作者:Sanshiki。
- 独立 mod,与被测 mod 解耦。被测 mod 不新增任何测试代码。
- 分发方式:源码放 GitHub,开发者 clone 到 `tModLoader/ModSources/TerrariumCore`,用自己的 tML 现场构建。创意工坊版以后可作为便利渠道,不是工作流的依赖。
- 运行隔离:独立 tML 存档目录(`-tmlsavedirectory`),只启用 Terrarium 和被测 mod。
- 结果形式:逐帧 PNG、拼接 GIF、等间隔抽帧的 contact sheet、日志、`result.json`。没有 ffmpeg,不录视频。
- 游戏以 1280x720 小窗口运行,由脚本启动并自动退出。

## 已核实的环境

- tML 安装目录:`E:\SteamLibrary\steamapps\common\tModLoader`,版本 `1.4.4.9+2026.09.3.1`,自带 dotnet。
- `tModLoader.dll` 内含这些命令行字符串:`-build`、`-nosteam`、`-skipselect`、`-player`、`-world`、`-tmlsavedirectory`、`-savedirectory`、`-modpath`、`-autoshutdown`、`-eac`。只确认字符串存在,参数语义未验证。
- python 3.13 可用,ffmpeg 未安装。
- 现有存档目录 `D:\Wu Zifei\Documents\My Games\Terraria\tModLoader` 含 Calamity 等大量 mod,所以不复用。
- 被测 mod(SummonerExpansionMod)已有 `SunbringerFlagTest` / `SunbringerFlagTestProj` 可作首个测试对象。

## 总体流程

```
agent 改代码
 └─ python <ModSources>/Terrarium/scripts/run.py --mod-src <被测mod路径> <场景>
     1. 编译:tModLoader.dll -build <Terrarium> 和 <被测mod>,输出到隔离存档,编译错误写入 build.log
     2. 启动:start-tModLoader.bat -nosteam -tmlsavedirectory .terrarium/save -player ... -world ...
        环境变量 TERRARIUM_RUN_DIR、TERRARIUM_SCENARIO
     3. Terrarium 在游戏内读场景 JSON,执行步骤,逐帧截图,写 result.json,然后退出游戏
     4. run.py 带超时看门狗(超时强杀进程),拼 GIF 和 contact sheet,收集本次 client.log,汇总 summary.md
 └─ agent 读取 .terrarium/runs/latest/ 下的结果,继续修改
```

## 仓库结构

```
Terrarium/                       clone 到 ModSources/Terrarium
├─ build.txt, *.cs               mod 本体
│   ├─ TerrariumSystem.cs        ModSystem:读场景、逐帧执行、截图、退出
│   ├─ TerrariumPlayer.cs        ModPlayer:模拟输入(controlUseItem/channel、鼠标世界坐标)
│   ├─ Steps/*.cs                各个场景动词的实现
│   └─ Capture.cs                后台缓冲读取并写 PNG,支持以玩家为中心裁剪
├─ scripts/
│   ├─ run.py                    编排:编译、启动、看门狗、收集结果
│   ├─ setup.py                  一次性准备隔离存档(enabled.json、config.json、测试角色/世界校验)
│   └─ requirements.txt          Pillow
├─ skill/terrarium.md            给 agent 的使用说明
└─ README.md                     安装与使用
```

被测 mod 一侧只多一个数据目录 `TerrariumTests/*.json`,放场景文件。

## 运行目录约定(`.terrarium/`,加入被测 mod 的 .gitignore)

- `save/`:隔离 tML 存档根。`Mods/enabled.json` 只启用 Terrarium 和被测 mod;`Players/Tester.plr`;`Worlds/Arena.wld`;`config.json` 设窗口 1280x720、静音。
- `runs/<时间戳>/`:`build.log`、`client.log`、`frames/NNNN.png`、`anim.gif`、`contact_sheet.png`、`result.json`、`summary.md`。
- `runs/latest`:指向最近一次运行。

## Terrarium mod 的行为

- 仅当环境变量 `TERRARIUM_RUN_DIR` 存在时启用,正常玩家环境零开销。
- 世界加载完成后读取场景,按游戏帧驱动步骤执行器。
- 截图在绘制完成后读取后台缓冲写 PNG,可配置裁剪区域和抽帧间隔。
- 异常和断言写入 `result.json`;结束时调用 `Main.instance.Exit()`,兜底 `Environment.Exit`。
- 通过 `ModContent.Find<...>("<ModName>/<Name>")` 按名字访问被测 mod,没有编译期依赖。

### 场景 JSON 动词

| 动词 | 作用 |
|---|---|
| `teleport` | 传送到竞技场坐标 |
| `clear_npcs` | 清除 NPC |
| `give` / `select` | 给予并选中物品 |
| `use` | 模拟按住使用若干帧,可指定鼠标世界坐标 |
| `spawn_projectile` | 生成弹幕,可指定 `ai[]` 初值 |
| `wait` | 等待若干帧 |
| `capture` | 每 N 帧截图,共 M 张 |
| `assert` | 断言条件并写入结果 |

需要强制被测 mod 内部状态时,可选地由被测 mod 暴露 `Mod.Call`。默认不做。

### 首个场景:`SunbringerFlagSwing`

拿到旗帜,依次完成挥舞、举起、插旗、回收,各阶段截图,并断言无异常。

## 实施顺序

0. 用户在游戏内用 Create Mod 创建空的 `Terrarium` mod。
1. **Spike(先验证再写代码)**:手动运行 `tModLoader.dll -build`(带 `-tmlsavedirectory`),确认能在隔离目录产出 `.tmod`;确认 `-player`/`-world` 是路径还是名字,是否需要 `-skipselect`,`-autoshutdown` 的含义。对照官方文档核对。若 `-build` 不满足,退路是 `dotnet build` 加 `tMLMod.targets`。
2. `setup.py` 与隔离存档;用户手动创建一次测试角色(无敌、背包带测试物品)和世界(平坦空旷、无敌人、固定白天)。
3. `run.py` 先做编译、启动、看门狗、收日志。
4. Terrarium 的截图与自动退出,跑通空场景。
5. 场景动词与 `SunbringerFlagSwing`;GIF 与 contact sheet 汇总。
6. 写 `skill/terrarium.md` 和 README;在被测 mod 的 AGENTS.md 加一小节"Terrarium 测试循环",并把"不要依赖 dotnet build"改成"以 tML `-build` 为准"。

## 安装(给二次开发者和 agent)

1. `git clone https://github.com/sanshiki/Terrarium.git`。
2. `pip install -r ModSources/Terrarium/scripts/requirements.txt`。
3. `python ModSources/Terrarium/scripts/setup.py`,按提示创建测试角色和世界。
4. 把 `skill/terrarium.md` 复制或链接到被测项目的 `.claude/skills/`,或用户级 skills 目录。

## 验证

- `python scripts/run.py --mod-src <路径> SunbringerFlagSwing` 无人干预完成:编译成功、窗口启动并进世界、生成 `frames/` 和 `anim.gif`、游戏自动退出、退出码 0,`summary.md` 列出各断言。
- 故意引入编译错误,确认 `run.py` 报告错误且不启动游戏。
- 故意在弹幕里抛异常,确认 `result.json` 与 `client.log` 中可见。
- 让 agent 读取 `contact_sheet.png`,确认旗帜布料形态可辨认。
- 不设置 `TERRARIUM_RUN_DIR` 时正常启动游戏,确认 Terrarium 不介入。

## 范围与风险

- 本次只覆盖单机场景。多人逻辑(主客户端决策、同步)留到第二阶段,用 `-server` 加客户端的组合验证。
- 命令行参数语义以 spike 结果为准,部分步骤可能要改成 mod 内自动点进世界。
- 窗口被遮挡或最小化时截图可能异常,运行期间不要操作该窗口。
- 首次创建测试角色和世界需要用户手动完成。
- `.tmod` 与 tML 版本绑定,所以采用源码构建,不发布预编译 `.tmod`。
