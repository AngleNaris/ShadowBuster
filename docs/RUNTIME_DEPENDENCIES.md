<!-- starcode:context-document
{
  "schemaVersion": 1,
  "id": "runtime-dependencies",
  "title": "ShadowBuster 运行时依赖清单与裁剪约定",
  "applicability": {
    "modules": ["runtime-dependencies", "runtime", "packaging"],
    "paths": ["packaging/runtime_sync.ps1", "packaging/runtime_sync_macos.sh", "tools/fetch_plugins.py"]
  },
  "dependsOn": ["workspace"],
  "sections": [
    {
      "id": "dependency-overview",
      "title": "运行时依赖口径与推理链直接依赖",
      "global": true
    },
    {
      "id": "pinned-and-pruned",
      "title": "显式 pin 清单、已移除依赖与体积裁剪约定",
      "global": false
    }
  ]
}
-->

<!-- starcode:section dependency-overview -->
# ShadowBuster 运行时依赖清单

v1.6.14 的 pedalboard 0.9.26 安装在内置 CPU 运行时中，打包态母带固定使用该解释器；GPU 环境版本继续为 1.6.11，仍用于 AI/分轨计算。旧 GPU 环境本身没有该包不影响母带，无需修改既有 CUDA 环境。

本文记录随安装包分发的 runtime（CPU torch）内全部 Python 依赖：哪些是推理链直接 import 的硬依赖（必须显式 pin），哪些仅为传递依赖，哪些训练侧依赖已在 v1.6.5 工作区整理中移除。依赖唯一声明点是 `packaging/runtime_sync.ps1`。

2026-09-19 迁移增量：无风格终段改为 `mastering/`，直接使用 numpy、scipy、soundfile、numba 与共享 `audio_metrics`（优先 pyloudnorm 测量）。用户参考新增固定依赖 matchering==2.0.6 / resampy==0.4.3，已装入开发音频解释器。

C+ 使用 ZL Limiter 0.0.1（AGPL-3.0）VST3 和现有的 pedalboard 0.9.26。Windows 运行 `python tools/fetch_plugins.py` 获取两款固定版本的插件。运行时装配和安装探针同时检查两款插件，FFmpeg 用于回读校验 C+ WAV 真峰值。 [ZL Limiter 源码与发布](https://github.com/ZL-Audio/ZLLimiter/releases/tag/0.0.1)

2026-11-05：母带密度段改为宿主 ZL Compressor 0.6.1（AGPL-3.0）VST3，新增 pedalboard==0.9.26（GPL-3.0）。插件二进制不入库：`python tools/fetch_plugins.py` 按固定 URL + SHA-256 下载 MSI、`msiexec /a` 解包到仓库 `plugins/`（gitignore），`runtime_sync.ps1` 复制为 `runtime/plugins/` 并校验。用户 EQ 同样独立；旧预置风格清理前，Soren 依赖暂不删除。Matchering 依赖 statsmodels，不能随 Soren 一并盲删。

## 推理链与直接依赖

| 链路 | 入口 | 直接 import |
|---|---|---|
| Lew 高频重建 | `Apollo/lew_upscale.py` | numpy、soundfile、torch、`look2hear.models`（→ torch、huggingface_hub） |
| Demucs 四轨分离 | `python -m demucs` | demucs 4.1.0（传递引入 einops、julius、lameenc、tqdm、pyyaml、safetensors、sphn） |
| DSP 四脚本 | `apollo_scripts/bass_enhance.py` 等 | numpy、soundfile、scipy |
| Soren 母带 | `Soren_src/core_decrypted.py` | numpy、pyloudnorm、librosa、soundfile、scipy、statsmodels、numba、cryptography（Fernet）、joblib |
| 外壳（exe，PyInstaller） | `main.py` | PySide6、numpy、soundfile |

<!-- starcode:section pinned-and-pruned -->
## 显式 pin 清单（runtime_sync.ps1）

torch==2.7.1、torchaudio==2.7.1、numpy==2.5.2、soundfile==0.14.0、scipy==1.18.0、librosa==1.0.0、numba==0.67.0、llvmlite==0.49.0、statsmodels==0.14.6、pyloudnorm==0.2.0、joblib==1.5.3、cryptography==50.0.0、setuptools==78.1.0、demucs==4.1.0、einops==0.8.2、julius==0.2.8、lameenc==1.8.4、tqdm==4.70.0、huggingface_hub==0.36.2、soxr==1.1.0、omegaconf==2.0.6

- `llvmlite`（numba 要求 `<0.50`）、`soxr`（librosa 要求 `>=1.0.0`）、`einops/julius/lameenc/tqdm`（demucs 直接要求）属于传递依赖，但为了可复现构建保持显式 pin。
- `huggingface_hub` 是 demucs 传递依赖 + `look2hear/models/base_model.py` 直接 import，必须显式声明。
- `joblib` 由 `soren_core.py` 直接 import。
- `setuptools` 为 Python 3.12 提供 distutils shim（`look2hear/utils/stft.py` 的 `LooseVersion`），成本极低，保留作兼容垫。
- `omegaconf==2.0.6` 元数据是旧式 `PyYAML>=5.1.*` 写法，需 pip 24.0 临时 shim 安装（见 `runtime_sync.ps1`）。

## 已移除的训练侧依赖（v1.6.5 整理）

以下包只在 look2hear 的训练/解析辅助模块中被引用，不在任何发布运行路径上，已经从依赖清单删除：

| 包 | 原引用位置（未运行） |
|---|---|
| pytorch-lightning==2.6.5 | `look2hear/models/base_model.py` 的 `serialize()`（lew 走 `from_pretrain`→`torch.load`，不触发） |
| lightning-utilities==0.15.3 | 仅 pytorch-lightning 的 METADATA 传递要求 |
| omegaconf==2.0.6* | `look2hear/utils/parser_utils.py`、`system/audio_litmodule.py`（训练侧） |
| torch-complex==0.4.4 | `look2hear/utils/complex_utils.py` |
| rich==15.0.0 | `look2hear/utils/lightning_utils.py` |

*omegaconf 仍在 pin 清单中：虽然主推理链不触发它，但其移除风险与收益评估未完成，保留至下一轮验证。

移除前已做两级验证：① 负向探针——屏蔽 5 个包后 `import look2hear.models` 成功；② 重建后的 runtime 通过 `look2hear.models` 导入探针与 htdemucs 离线加载。若未来启用 look2hear 训练/解析 CLI，需把上表包加回。

## 体积裁剪约定（runtime_sync.ps1 [4b]）

- 删：`__pycache__`、`torch/include`、site-packages 根下的 0 字节 `.whl` 残留。
- 不删：sklearn（Soren 的 `model/` 是含 sklearn 对象的 joblib pickle，反序列化需要）；numba/statsmodels/pandas（Soren 硬依赖）。
