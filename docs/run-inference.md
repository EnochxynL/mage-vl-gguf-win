# 完整跑一遍推理（Windows，2026-12 验证）

三个仓库并排放在 `D:\MY_WORK\GGUF\REPO\`：

```
REPO/
├── codec-video-prep-win/   预处理引擎（patched ffmpeg + native reader）
├── llama.cpp/              运行时（mtmd positions + 段内文本 + 示例）
└── mage-vl-gguf-win/       本仓：环境、编排、格式转换、本文档
```

权重（GGUF + mmproj）在 `D:\MY_WORK\GGUF\out\`，体积大，不放进任何仓库。
`clip60.mp4` 在 `D:\MY_WORK\GGUF\`。

## 前置条件

| 依赖 | 检查 |
|---|---|
| MSYS2 mingw64 工具链 | `C:\msys64\mingw64\bin\g++.exe --version` |
| VS2022 BuildTools | `C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat` |
| uv | `uv --version` |
| ffmpeg / ffprobe | `D:\MY_WORK\GGUF\bin\media\` |
| 权重 | `out\Mage-VL-Q4_K_M.gguf`、`out\mmproj-Mage-VL-BF16.gguf` |

## 0. 环境（只做一次；仓库搬动后需重做）

```powershell
cd D:\MY_WORK\GGUF\REPO\mage-vl-gguf-win
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1
```

- 克隆 fork 到 `.vendor/`、构建 patched ffmpeg（约 10 分钟）、`uv sync`
- 之后跑 `scripts\fix_runtime_dlls.py` 把运行库复制到扩展旁（bootstrap 已包含）

**关键坑（本次踩到）**：构建进程里 `g++` 的子进程（cc1plus）找不到 DLL 会**静默返回 1**。
必须让 PATH 含 Windows 形式的 mingw 目录：

```powershell
$env:PATH = "C:\msys64\mingw64\bin;C:\msys64\usr\bin;" + $env:PATH
$env:CXX = "C:/msys64/mingw64/bin/g++.exe"
$env:MINGW_BIN = "C:/msys64/mingw64/bin"
uv sync
```

**仓库搬动后**旧 `.venv` 的 uv trampoline 会失效（`failed to canonicalize script path`）：

```powershell
Remove-Item -Recurse -Force .venv
uv sync
.venv\Scripts\python.exe scripts\fix_runtime_dlls.py
```

## 1. 构建运行时示例（只做一次）

```powershell
powershell -NoProfile -Command "& 'D:\MY_WORK\GGUF\REPO\mage-vl-gguf-win\scripts\build_llama_example.bat'"
```

产物：`REPO\llama.cpp\build-win\bin\llama-mtmd-positions.exe`（约 1-3 分钟增量，首次约 8 分钟）。

## 2. 预处理 + 导出

```powershell
cd D:\MY_WORK\GGUF\REPO\mage-vl-gguf-win
$env:PATH = "C:\msys64\mingw64\bin;C:\msys64\usr\bin;D:\MY_WORK\GGUF\bin\media;" + $env:PATH
$env:MAGEVL_MODEL_DIR = "D:\MY_WORK\GGUF\REPO\mage-vl-gguf-win\.vendor\model-code"

uv run magevl-prep --video ..\..\clip60.mp4 --out ..\..\delivery_out
uv run magevl-export --dir ..\..\delivery_out
```

产物（`delivery_out\`）：

```
canvas_000.jpg ... canvas_035.jpg     36 张画布
canvas_000.pos.bin ...               块序 positions（给 llama.cpp）
canvas_000.parts.txt ...             时间戳文本段
meta.json / src_patch_position.npy   官方契约
```

模型代码若不存在会从 `microsoft/Mage-VL` 拉取（只取代码与分词器，不取权重）。

## 3. 推理

```powershell
$D = "D:\MY_WORK\GGUF\delivery_out"
$imgs  = (Get-ChildItem "$D\canvas_*.jpg"     | Sort-Object Name | % FullName) -join ","
$pos   = (Get-ChildItem "$D\canvas_*.pos.bin" | Sort-Object Name | % FullName) -join ","
$parts = (Get-ChildItem "$D\canvas_*.parts.txt" | Sort-Object Name | % FullName) -join ","

D:\MY_WORK\GGUF\REPO\llama.cpp\build-win\bin\llama-mtmd-positions.exe `
  -m D:\MY_WORK\GGUF\out\Mage-VL-Q4_K_M.gguf `
  --mmproj D:\MY_WORK\GGUF\out\mmproj-Mage-VL-BF16.gguf `
  --image $imgs --image-positions $pos --image-parts $parts `
  --chat-template --temp 0 -n 100 -ngl 0 `
  -p "Summarize this video in detail: who appears, what they do, and the setting."
```

CPU 上约 7 分钟（36 画布）。`-ngl 0` 强制 CPU；GPU 路径在本机（Kepler）不可用。

## 本次验证结果

| 步骤 | 结果 |
|---|---|
| 移动后重建 venv + sync | ✅ 扩展 `5` 个方法 |
| 构建 `llama-mtmd-positions` | ✅ `BUILD_OK` |
| `magevl-prep` | ✅ 36 画布 |
| `magevl-export` | ✅ 36 positions + 36 parts |
| 推理 | ✅ 连贯描述：男子对麦克风演唱、彩色玻璃窗、白色外套配拱门砖墙、女子白衣舞蹈、铁丝网 |

## 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| `g++ ... returned non-zero exit status 1` 且无输出 | PATH 缺 Windows 形式 mingw 目录，见第 0 节 |
| `uv trampoline failed to canonicalize script path` | 仓库搬动后旧 venv 失效，删 `.venv` 重来 |
| `DLL load failed while importing cv_reader_fast` | 跑 `scripts\fix_runtime_dlls.py` |
| `cv-preinfer not found` | fork 未安装：`uv sync`（依赖顺序见 README） |
| 推理输出"distorted/glitchy" | 检查是否提供了 `--image-positions`（块序）和 `--image-parts` |
| 想复现 official 数值 | 固定 `--thread-type frame`（默认） |
