"""LoRA 参数计数对账：把 8,798,208 这个实测值从公式推一遍，并查清日志里
"总计 323,917,696" 为什么比模型真实参数量小。只读，不训练。
"""
import torch
from transformers import AutoConfig, AutoModelForCausalLM

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import paths  # noqa: E402

BASE = str(paths.model_dir())
cfg = AutoConfig.from_pretrained(BASE)

print("config: hidden=%d layers=%d heads=%d kv=%d inter=%d vocab=%d tie=%s"
      % (cfg.hidden_size, cfg.num_hidden_layers, cfg.num_attention_heads,
         cfg.num_key_value_heads, cfg.intermediate_size, cfg.vocab_size, cfg.tie_word_embeddings))

# ---- 真实结构（fp32 CPU 建模，不算权重值）
model = AutoModelForCausalLM.from_config(cfg)
total = sum(p.numel() for p in model.parameters())
print("\n真实总参数      %,d".replace(",", "") % total if False else f"\n真实总参数      {total:,}")

emb = model.get_input_embeddings().weight.numel()
print(f"其中 embedding  {emb:,}")
print(f"非 embedding    {total - emb:,}")

# ---- LoRA 每层形状
r = 16
hidden, kv = cfg.hidden_size, cfg.num_key_value_heads * (cfg.hidden_size // cfg.num_attention_heads)
dims = {
    "q_proj": (hidden, hidden),
    "k_proj": (kv, hidden),
    "v_proj": (kv, hidden),
    "o_proj": (hidden, hidden),
    "gate_proj": (cfg.intermediate_size, hidden),
    "up_proj": (cfg.intermediate_size, hidden),
    "down_proj": (hidden, cfg.intermediate_size),
}
print(f"\n--- r={r} 每层 LoRA 参数 = r × (in + out) ---")
per_layer = 0
for name, (out_f, in_f) in dims.items():
    n = r * (out_f + in_f)
    per_layer += n
    print(f"  {name:<10} ({out_f:>5} x {in_f:>5})  ->  {n:>7,}")
print(f"  每层合计 {per_layer:,}  x {cfg.num_hidden_layers} 层 = {per_layer * cfg.num_hidden_layers:,}")

for rank in (4, 8, 16, 32):
    print(f"  若 r={rank:<3} -> {per_layer * cfg.num_hidden_layers // 16 * rank:,}")

# ---- 只有 q/v 的经典配置
qv = (r * (hidden + hidden)) + (r * (kv + hidden))
print(f"  仅 q_proj+v_proj（r={r}）: {qv * cfg.num_hidden_layers:,}")

# ---- 为什么插件日志里的“总计”是 323,917,696
del model
torch.cuda.empty_cache()
from transformers import BitsAndBytesConfig
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16)
m = AutoModelForCausalLM.from_pretrained(BASE, quantization_config=bnb, device_map="cuda")
m = prepare_model_for_kbit_training(m, use_gradient_checkpointing=True)
m = get_peft_model(m, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05,
                                 target_modules="all-linear", task_type="CAUSAL_LM"))
q_total = sum(p.numel() for p in m.parameters())
q_train = sum(p.numel() for p in m.parameters() if p.requires_grad)
print(f"\n4bit 加载后 numel 求和（插件用的就是这个）：{q_total:,}")
print(f"其中 requires_grad：{q_train:,}")
print(f"差值（少掉的部分）：{total - q_total:,}")
print("\n说明：bnb 把权重打包成 uint8（4bit），Params4bit 的 numel() 只数打包后的元素，")
print("      所以总参数被低估；可训练参数是普通 fp16/bf16 的 LoRA 权重，不受影响。")
