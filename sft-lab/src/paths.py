"""模型目录解析：不在各个脚本里写死绝对路径。

查找顺序（命中即用）：
  1. 环境变量 `ROUTE_MODEL_DIR`：可以是模型目录本身，也可以是它的父目录；
  2. `<repo>/models/<NAME>`：把模型放在仓库旁（权重已被 .gitignore 排除）；
  3. `<repo>/../models/<NAME>`；
  4. 迁移前的历史位置（仅当它仍存在时生效，方便本机过渡）。

找不到就抛 SystemExit 并给出可操作的提示——而不是让 transformers 抛一长串堆栈，
或者更糟：静默去 HuggingFace 下载一个同名模型。
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL_NAME = "Qwen2.5-0.5B-Instruct"
ENV_KEY = "ROUTE_MODEL_DIR"

# 历史位置：迁移到 tjxt 仓库之前模型待的地方，保留只为本机过渡
LEGACY_MODEL_ROOT = Path("E:/learning/DeepLearning/LoRA/models")


def _looks_like_model(path: Path) -> bool:
    """config.json + 至少一个权重文件，才算一个可加载的模型目录。"""
    if not path.is_dir() or not (path / "config.json").is_file():
        return False
    return any(child.suffix in {".safetensors", ".bin"} for child in path.iterdir() if child.is_file())


def candidates() -> list[Path]:
    found: list[Path] = []
    override = os.environ.get(ENV_KEY, "").strip()
    if override:
        base = Path(override).expanduser()
        # 允许指到父目录，也允许指到模型目录本身
        found.extend([base, base / MODEL_NAME])
    found.extend([
        ROOT / "models" / MODEL_NAME,
        ROOT.parent / "models" / MODEL_NAME,
        LEGACY_MODEL_ROOT / MODEL_NAME,
    ])
    return found


def model_dir() -> Path:
    """返回可加载的模型目录；找不到时退出并说明怎么修。"""
    tried = candidates()
    for path in tried:
        if _looks_like_model(path):
            return path
    hint = "\n".join(f"  - {path}" for path in tried)
    raise SystemExit(
        "找不到模型目录。按顺序试过：\n"
        f"{hint}\n\n"
        "修法（三选一）：\n"
        f"  1. 设置环境变量：$env:{ENV_KEY}='<模型目录或它的父目录>'\n"
        f"  2. 把模型放到 {ROOT / 'models' / MODEL_NAME}\n"
        "  3. 训练/评测时显式传 --model <模型目录>"
    )
