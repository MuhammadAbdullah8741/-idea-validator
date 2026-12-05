from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="QLoRA supervised fine-tuning for the scorer.")
    parser.add_argument("train_file", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--model", default="TinyLlama/TinyLlama-1.1B-Chat-v1.0")
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    args = parser.parse_args()

    try:
        import torch
        from datasets import load_dataset
        from peft import LoraConfig, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        from trl import SFTConfig, SFTTrainer
    except ImportError as exc:
        raise SystemExit(
            "Training dependencies are missing. Install jobs/finetune/requirements-training.txt "
            "inside a CUDA-capable environment."
        ) from exc

    if not torch.cuda.is_available():
        raise SystemExit(
            "This QLoRA script requires an NVIDIA CUDA GPU. No CUDA device is available here; "
            "run this command on a CUDA host after copying the validated train split."
        )
    # PyTorch may report emulated BF16 on T4; its backward GEMM needs SM 8.0+.
    use_bf16 = torch.cuda.get_device_capability()[0] >= 8
    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16

    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=compute_dtype,
        bnb_4bit_use_double_quant=True,
    )
    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        args.model, quantization_config=quantization, device_map="auto",
        dtype=compute_dtype,
    )
    model = prepare_model_for_kbit_training(model)
    dataset = load_dataset("json", data_files=str(args.train_file), split="train")
    peft_config = LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
        task_type="CAUSAL_LM", target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    )
    config = SFTConfig(
        output_dir=str(args.output_dir), num_train_epochs=args.epochs,
        learning_rate=args.learning_rate, per_device_train_batch_size=1,
        gradient_accumulation_steps=8, gradient_checkpointing=True,
        bf16=use_bf16, fp16=not use_bf16,
        logging_steps=10, save_strategy="epoch", report_to="none",
        max_length=2048,
    )
    trainer = SFTTrainer(
        model=model, args=config, train_dataset=dataset,
        processing_class=tokenizer, peft_config=peft_config,
    )
    # TinyLlama's model config defaults to BF16. Keep trainable adapters FP32 so
    # FP16 GradScaler on T4 never receives half-precision gradients.
    if not use_bf16:
        for parameter in trainer.model.parameters():
            if parameter.requires_grad and parameter.dtype != torch.float32:
                parameter.data = parameter.data.float()
        if any(
            parameter.requires_grad and parameter.dtype != torch.float32
            for parameter in trainer.model.parameters()
        ):
            raise RuntimeError("T4 training still has non-FP32 trainable parameters")
    print(
        f"GPU={torch.cuda.get_device_name(0)} compute_dtype={compute_dtype} "
        f"trainable_dtypes={sorted({str(p.dtype) for p in trainer.model.parameters() if p.requires_grad})}",
        flush=True,
    )
    result = trainer.train()
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "training_metrics.json").write_text(
        json.dumps(result.metrics, indent=2, default=str), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
