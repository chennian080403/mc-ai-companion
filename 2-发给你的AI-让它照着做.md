# 给 AI：帮用户搭起《我的世界》Numen AI 语音陪玩（含防崩补丁与按键插件）

目标：在用户电脑的 Minecraft Java 版（Forge 1.20.1 + Numen 模组）里接通「按 V 本地 SenseVoice 听写 → 大模型决策 → MiMo 语音 1.25x 播报」，并打上 Numen 右键背包不崩补丁和 `numen-modkeys`（ALT 连锁挖矿 + B 开背包）插件。

## 1. 先查清对方电脑

| 要弄清的 | 怎么查 / 不清楚怎么办 |
|---|---|
| 操作系统与启动器 | Mac 还是 Windows；Mac 的 Minecraft 目录通常是 `~/Library/Application Support/minecraft`（或启动器隔离目录），启动器是「愚者 / HMCL / Prism」哪一个 |
| 模组清单 | 查 `<MC>/mods/` 里有没有 `numen-forge-*-all.jar`、`ftb-ultimine-forge*`、`sophisticatedbackpacks*` |
| Python、ffmpeg 与 SenseVoice | 确认 `python3 --version`、`ffmpeg -version`，以及是否有本地 SenseVoice 转写脚本（`~/.local/bin/sensevoice-asr`）；没有则引导用户先搭好本地 SenseVoice 或改 `sensevoice-server.py` 对接现有本地 STT |
| Java 17 JDK | 如果需要从源码重编 `numen-modkeys`，检查是否有 JDK 17（`javac -version`） |
| 模型与语音 Key | 问用户要：大脑模型的 OpenAI 兼容接口地址和 Key（推荐 DeepSeek，关思考更快），以及小米 MiMo API Key（做语音合成） |

## 2. 核心原理

1. **本地语音代理（`:8766`）一拖二**：
   - `/v1/audio/transcriptions` 接收游戏按 V 录下的音频，转交本地 SenseVoice 听写（关闭大模型纠错，保证全本地 0.3s 级响应）；
   - `/v1/chat/completions` 原样转发给小米 MiMo TTS，再用 `ffmpeg` 把拿回来的 WAV 加速 `1.25` 倍（`atempo=1.25`）交回给游戏播放。
2. **字节码补丁修右键背包崩溃**：Numen 的 `numen.use.item` 在 `UseApi.class` 里声明只返回 `Clicks$Clicked`，右键背包弹出界面（`Window`）时读成点击结果会崩溃。补丁脚本把返回签名等长替换成 `Clicks$Pressed`，与开箱子一致。
3. **按键插件直接调模组服务端处理函数**：Numen 只代发原版数据包，模组客户端按键它够不着。`numen-modkeys` 通过 `NumenPlugins.register("modkey", ...)` 暴露 `modkey.ultimine.on()/off()` 和 `modkey.backpack.open()`，直接在服务端调 `FTBUltimine.instance.setKeyPressed` 与 `BackpackOpenMessage.handleMessage`。
4. **Mac 麦克风授权挂在 `.app` 上**：启动器脚本如果最后直接 `exec java`，macOS TCC 会把负责方算成裸 `java` 二进制、导致不弹授权弹窗且录到静音。把 `launcher-source.c` 编成原生可执行入口，用 `posix_spawn` 把 `launcher.sh` 当子进程拉起，并在 `Info.plist` 加 `NSMicrophoneUsageDescription` + `codesign --force --deep -s -`。

## 3. 流程

```text
玩家按 V 说话 → 启动器（已修麦克风权限）→ Numen 录音
   → 本地语音代理 :8766（SenseVoice 听写）
   → 大脑 LLM（如 DeepSeek，关思考）→ 同伴写 Lua 调 numen.* + modkey.* 干活
   → 回复文字 → 本地语音代理 :8766（转发 MiMo + atempo 1.25x 写文件加速）→ 游戏内播放
```

## 4. 关键格式与参考脚本

`3-参考脚本（作者机器上在跑的，AI照着改）/` 包含：

| 路径 | 作用 |
|---|---|
| `1-本地语音代理-sensevoice-server.py` | 跑在 `127.0.0.1:8766` 的本地 STT + MiMo 加速代理 |
| `2-背包不崩补丁-patch-numen-useitem.py` | 给 `numen-forge-*-all.jar` 打补丁及 `--check` 自检 |
| `3-按键插件源码-numen-modkeys/` | Forge 1.20.1 模组源码（`src/` + `build.sh`） |
| `4-Mac启动器麦克风修复-launcher-source.c` | 原生 C 入口源码（解决 macOS 按 V 录静音） |
| `5-人设示例-大肥鱼.md` | 同伴人设模板（放 `<MC>/config/numen/persona/`） |
| `6-配置模板/` | `numen_api-common.example.toml`、`voice.example.json`、`providers.example.json` |

配置关键点：
- `voice.json` 里的 `url` **必须**指向 `http://127.0.0.1:8766`（不要填小米官方地址，否则不会走 1.25 倍加速）；
- `providers.json` 建议把思考参数设为关闭（`reasoning_effort: "off"`），对话反应能压到 1～2 秒；
- `options.txt`（游戏退出后改）：把冲突按键（如第一人称切换 `toggle_first_person` 等）的 V 键改成 `key.keyboard.unknown`，让 `V` 只归 Numen 语音。

## 5. 实现细节（实测踩过的坑）

1. **加速 WAV 必须落临时文件再交给 ffmpeg 输出，不能走 `pipe:1`**：通过管道输出的 WAV 头里数据长度是占位符 `0xFFFFFFFF`，Numen 游戏客户端读它会直接报错播不出声音。`sensevoice-server.py` 已用临时文件 + `-bitexact` 规避，别改成纯内存管道。
2. **MiMo 的 `speed` 参数实测几乎无效**：用提示词写「语速快一些」只快约 7%，必须靠服务端 `ffmpeg` `atempo=1.25` 实打实加速。
3. **改 `voice.json` / `providers.json` 必须在游戏完全退出后改**：游戏运行时退出会把内存里的旧配置写回磁盘覆盖你的修改。
4. **插件装好后同伴还是说「按不了 ALT」**：旧对话记录（`config/numen/companions/<UUID>/chat.jsonl`）和记忆里写的「做不到」会压过 `<api>` 里的新动作说明。插件注释里要写明「你没有键盘，但这个动作替你按」，加完插件建议清掉旧 `chat.jsonl` 重新让它读人设与新 API。
5. **切换新人设没生效**：直接改文件不会触发 Numen 的 `<persona-change>`，旧对话会压过新人设。请在游戏内设置界面切一次人设，或征得用户同意后清理 `chat.jsonl`。
6. **Numen 每次升级都会覆盖 `UseApi` 补丁**：升级完 `numen-forge-*.jar` 后，重跑一次 `python3 -I patch-numen-useitem.py` 即可。

## 6. 落地顺序与验收

1. **起语音服务**：把 `sensevoice-server.py` 放到 PATH（如 `~/.local/bin/sensevoice-server`，`chmod +x`），确认 `ASR_SCRIPT` 指向用户的本地 SenseVoice 转写脚本，后台拉起：`nohup ~/.local/bin/sensevoice-server > ~/Library/Logs/sensevoice-server.log 2>&1 &`，用 `curl -s http://127.0.0.1:8766/` 验证返回 `{"ok": true, "backend": "sensevoice-local"}`。
2. **打背包补丁**：改 `patch-numen-useitem.py` 的 `MC` 为用户实际游戏目录，运行 `python3 -I patch-numen-useitem.py` 和 `--check` 确认 `✓ 已打过补丁`。
3. **编译按键插件（按需）**：如果用户装了 FTB Ultimine 或 Sophisticated Backpacks，改 `build.sh` 的 `MC` 与 `JDK` 路径后运行 `./build.sh`，确认生成 `<MC>/mods/numen-modkeys.jar`。
4. **修 Mac 启动器麦克风（仅 macOS 出现静音时）**：备份原 `Info.plist` 和入口，将原入口脚本重命名为 `launcher.sh`，用 `clang -O2 -o Contents/MacOS/launcher launcher-source.c` 编译原生入口，在 `Info.plist` 加 `NSMicrophoneUsageDescription` 并把 `CFBundleExecutable` 改为 `launcher`，最后 `codesign --force --deep -s - <启动器.app>`。
5. **写入游戏配置**：确保游戏已退出，照 `6-配置模板/` 写好 `numen_api-common.toml`、`voice.json`、`providers.json`（填入用户提供的真实 Key）和 `persona/大肥鱼.md`。
6. **请用户开游戏验收**：进游戏在设置里绑定同伴与人设，按 `V` 说话，核对 `<MC>/logs/latest.log` 里出现 `numen_modkeys`、`numen-stt`、`numen-voice … 合成完成`，且同伴能听懂指令、用声音回答、用 `modkey.ultimine` 连锁挖矿不崩背包。
