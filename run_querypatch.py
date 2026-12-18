"""Generate raw predictions from Qwen3.5-2B with an optional QueryPatch LoRA adapter."""

import argparse
import json
from pathlib import Path


BASE_MODEL = 'Qwen/Qwen3.5-2B'
BASE_REVISION = '15852e8c16360a2fea060d615a32b45270f8a8fc'


def validate_adapter(adapter):
    if not all(
        (adapter / name).is_file()
        for name in ('adapter_config.json', 'adapter_model.safetensors')
    ):
        raise ValueError('The adapter directory needs adapter_config.json and adapter_model.safetensors.')


def load_completion(adapter=None, device='cpu', base_revision=BASE_REVISION):
    import torch
    from transformers import AutoModelForImageTextToText, AutoTokenizer, GenerationConfig

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, revision=base_revision)
    model = AutoModelForImageTextToText.from_pretrained(
        BASE_MODEL, revision=base_revision, dtype=torch.bfloat16,
    ).to(device)
    if adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, str(adapter))
    model.eval()
    generation = GenerationConfig(
        do_sample=False, max_new_tokens=512, eos_token_id=tokenizer.eos_token_id,
        pad_token_id=tokenizer.pad_token_id,
    )

    def complete(messages):
        inputs = tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True,
            enable_thinking=False, return_dict=True, return_tensors='pt',
        ).to(device)
        with torch.inference_mode():
            tokens = model.generate(**inputs, generation_config=generation)
        return tokenizer.decode(tokens[0, inputs['input_ids'].shape[-1]:], skip_special_tokens=True)

    return complete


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
    if args.adapter:
        try:
            validate_adapter(args.adapter)
        except ValueError as error:
            parser.error(str(error))
    prompts = [
        json.loads(line) for line in args.prompts.read_text(encoding='utf-8-sig').splitlines()
        if line.strip()
    ]
    if not prompts:
        parser.error('The prompt file is empty.')

    complete = load_completion(args.adapter, args.device, args.base_revision)
    with args.output.open('x', encoding='utf-8') as output:
        for row in prompts:
            completion = complete(row['messages'])
            output.write(json.dumps({'id': row['id'], 'output': completion}) + '\n')
            output.flush()
            print(f"Generated {row['id']}", flush=True)


if __name__ == '__main__':
    main()
