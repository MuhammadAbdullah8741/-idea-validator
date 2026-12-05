"""Load an imported LoRA adapter with its local base model and run one forward pass."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_model", type=Path)
    parser.add_argument("adapter", type=Path)
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    started = time.monotonic()
    tokenizer = AutoTokenizer.from_pretrained(args.adapter)
    base = AutoModelForCausalLM.from_pretrained(
        args.base_model, dtype=torch.float32, low_cpu_mem_usage=True
    )
    model = PeftModel.from_pretrained(base, args.adapter)
    model.eval()
    inputs = tokenizer("Score one idea.", return_tensors="pt")
    with torch.no_grad():
        output = model(**inputs)
    result = {
        "adapter_loaded": True,
        "base_model": str(args.base_model),
        "adapter": str(args.adapter),
        "logits_shape": list(output.logits.shape),
        "elapsed_seconds": round(time.monotonic() - started, 2),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
