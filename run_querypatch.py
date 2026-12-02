"""Generate raw predictions from Qwen3.5-2B with an optional QueryPatch LoRA adapter."""

import argparse
import json
from pathlib import Path


BASE_MODEL = 'Qwen/Qwen3.5-2B'
BASE_REVISION = '15852e8c16360a2fea060d615a32b45270f8a8fc'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prompts', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--adapter', type=Path, help='Directory containing the exported PEFT adapter')
    parser.add_argument('--base-revision', default=BASE_REVISION)
    parser.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    args = parser.parse_args()

    if args.output.exists():
        parser.error(f'Output already exists: {args.output}')
    if args.adapter and not all(
        (args.adapter / name).is_file()
        for name in ('adapter_config.json', 'adapter_model.safetensors')
    ):
        parser.error('The adapter directory needs adapter_config.json and adapter_model.safetensors.')
    prompts = [
        json.loads(line) for line in args.prompts.read_text(encoding='utf-8-sig').splitlines()
        if line.strip()
    ]
    if not prompts:
        parser.error('The prompt file is empty.')

    import torch
    from transformers import AutoModelForImageTextToText, AutoTokenizer, GenerationConfig

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, revision=args.base_revision)
    model = AutoModelForImageTextToText.from_pretrained(
        BASE_MODEL, revision=args.base_revision, dtype=torch.bfloat16,
    ).to(args.device)
    if args.adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, str(args.adapter))
    model.eval()
    generation = GenerationConfig(
        do_sample=False, max_new_tokens=512, eos_token_id=tokenizer.eos_token_id,
        pad_token_id=tokenizer.pad_token_id,
    )

    with torch.inference_mode(), args.output.open('x', encoding='utf-8') as output:
        for row in prompts:
            inputs = tokenizer.apply_chat_template(
                row['messages'], tokenize=True, add_generation_prompt=True,
                enable_thinking=False, return_dict=True, return_tensors='pt',
            ).to(args.device)
            tokens = model.generate(**inputs, generation_config=generation)
            completion = tokenizer.decode(tokens[0, inputs['input_ids'].shape[-1]:], skip_special_tokens=True)
            output.write(json.dumps({'id': row['id'], 'output': completion}) + '\n')
            output.flush()
            print(f"Generated {row['id']}", flush=True)


if __name__ == '__main__':
    main()
