"""Optional local LoRA training and loopback inference for Seneca."""
import argparse
from getpass import getpass
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import math
import os
from pathlib import Path
from random import Random
import shutil
from socket import timeout

from seneca_desktop.local_training import MAX_FILE_BYTES, MIN_EXAMPLES, unpack_examples

MODEL = 'seneca-local-tutor'
MAX_TOKENS = 1024
MAX_REQUEST = 128 * 1024
DEFAULT_PORT = 11435


def read_examples(path):
    with path.open('rb') as stream:
        data = stream.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError('The training file is too large.')
    return unpack_examples(data, getpass('Training file password: '))


def load_base(path):
    if not path.is_dir():
        raise ValueError('Choose a local model folder with safetensors weights.')
    import torch
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer

    torch.set_num_threads(min(4, os.cpu_count() or 1))
    settings = dict(local_files_only=True, trust_remote_code=False)
    config = AutoConfig.from_pretrained(path, **settings)
    if config.model_type != 'qwen2':
        raise ValueError('Choose a Qwen2 or Qwen2.5 Instruct model in Transformers format.')
    tokenizer = AutoTokenizer.from_pretrained(path, **settings)
    if not tokenizer.chat_template:
        raise ValueError('The local model needs an Instruct chat template.')
    model = AutoModelForCausalLM.from_pretrained(path, config=config, use_safetensors=True, **settings)
    return model, tokenizer


def encode_example(tokenizer, question, answer):
    user = [{'role': 'user', 'content': question}]
    dialogue = [*user, {'role': 'assistant', 'content': answer}]
    prefix = tokenizer.apply_chat_template(user, tokenize=True, add_generation_prompt=True)
    tokens = tokenizer.apply_chat_template(dialogue, tokenize=True)
    if tokens[:len(prefix)] != prefix or len(tokens) <= len(prefix):
        raise ValueError('This model’s chat template cannot separate the question from its answer.')
    if len(tokens) > MAX_TOKENS:
        raise ValueError(f'An example is longer than {MAX_TOKENS} tokens. Shorten long exchanges and export again.')
    return tokens, [-100] * len(prefix) + tokens[len(prefix):]


def batch(torch, encoded):
    tokens, labels = encoded
    return {'input_ids': torch.tensor([tokens]), 'labels': torch.tensor([labels]), 'use_cache': False}


def train(base, output, pairs, epochs):
    import torch
    from peft import LoraConfig, TaskType, get_peft_model

    if output.exists():
        raise ValueError('Choose a new adapter folder to keep the previous tutor available.')
    torch.manual_seed(2026)
    model, tokenizer = load_base(base)
    data = [(question, encode_example(tokenizer, question, answer)) for question, answer in pairs]
    rng = Random(2026)
    rng.shuffle(data)
    holdout_questions = {question for question, _ in data[:max(1, len(data) // 8)]}
    training = [row for question, row in data if question not in holdout_questions]
    evaluation = [row for question, row in data if question in holdout_questions]
    if len(training) < MIN_EXAMPLES - 1:
        raise ValueError('Choose more examples with different questions for a separate training and evaluation set.')
    model = get_peft_model(model, LoraConfig(task_type=TaskType.CAUSAL_LM, r=8,
                                            lora_alpha=16, lora_dropout=.05,
                                            target_modules=['q_proj', 'v_proj']))

    def held_out_loss():
        model.eval()
        with torch.inference_mode():
            return sum(model(**batch(torch, sample)).loss.item() for sample in evaluation) / len(evaluation)

    before = held_out_loss()
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=2e-4)
    for epoch in range(epochs):
        model.train()
        rng.shuffle(training)
        for sample in training:
            optimizer.zero_grad(set_to_none=True)
            loss = model(**batch(torch, sample)).loss
            if not torch.isfinite(loss):
                raise ValueError('Training did not converge. No adapter was saved.')
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        print(f'Epoch {epoch + 1}/{epochs} finished.', flush=True)
    after = held_out_loss()
    if not math.isfinite(before) or not math.isfinite(after):
        raise ValueError('Evaluation failed. No adapter was saved.')
    output.mkdir(mode=0o700)
    try:
        model.save_pretrained(output, safe_serialization=True, save_embedding_layers=False)
        metrics = dict(training=len(training), held_out=len(evaluation), loss_before=before, loss_after=after)
        (output / 'seneca-training-report.json').write_text(json.dumps(metrics, indent=2), encoding='utf-8')
    except BaseException:
        shutil.rmtree(output)
        raise
    print(f'Saved a local adapter. Held-out loss was {before:.3f} before and {after:.3f} after.')
    return metrics


def infer(base, adapter):
    import torch
    from peft import PeftModel

    if not (adapter / 'adapter_model.safetensors').is_file():
        raise ValueError('Choose a trained Seneca adapter folder.')
    config = json.loads((adapter / 'adapter_config.json').read_text(encoding='utf-8'))
    if config.get('peft_type') != 'LORA':
        raise ValueError('Choose a local LoRA adapter.')
    model, tokenizer = load_base(base)
    model = PeftModel.from_pretrained(model, adapter, local_files_only=True)
    model.eval()

    def answer(messages):
        tokens = tokenizer.apply_chat_template(messages, tokenize=True,
                                               add_generation_prompt=True, return_tensors='pt')
        if tokens.shape[-1] > 4096:
            raise ValueError('Start a shorter chat or select fewer source excerpts.')
        with torch.inference_mode():
            generated = model.generate(tokens, attention_mask=torch.ones_like(tokens), max_new_tokens=256,
                                       do_sample=False, pad_token_id=tokenizer.pad_token_id)
        return tokenizer.decode(generated[0, tokens.shape[-1]:], skip_special_tokens=True).strip()

    return answer


class TutorRequest(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *args):
        pass

    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if (self.path != '/v1/chat/completions' or self.headers.get('Origin')
                or self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}'):
            self.send_json(403, {'error': 'Use the local Seneca connection.'})
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= MAX_REQUEST or self.headers.get_content_type() != 'application/json':
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            messages = data['messages']
            if (data.get('model') != MODEL or data.get('stream', False)
                    or not isinstance(messages, list) or not 1 <= len(messages) <= 18):
                raise ValueError()
            for message in messages:
                if (not isinstance(message, dict) or message.get('role') not in ('system', 'user', 'assistant')
                        or not isinstance(message.get('content'), str)):
                    raise ValueError()
        except (ValueError, TypeError, KeyError, UnicodeError, timeout):
            self.send_json(400, {'error': 'Invalid local tutor request.'})
            return
        try:
            answer = self.server.answer(messages)
        except (RuntimeError, ValueError):
            self.send_json(422, {'error': 'The local model could not answer this request.'})
            return
        if not answer:
            self.send_json(422, {'error': 'The local model returned an empty answer.'})
            return
        self.send_json(200, {'choices': [{'message': {'role': 'assistant', 'content': answer}}]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    training = commands.add_parser('train')
    training.add_argument('--base', type=Path, required=True)
    training.add_argument('--examples', type=Path, required=True)
    training.add_argument('--output', type=Path, required=True)
    training.add_argument('--epochs', type=int, choices=(1, 2, 3), default=2)
    serving = commands.add_parser('serve')
    serving.add_argument('--base', type=Path, required=True)
    serving.add_argument('--adapter', type=Path, required=True)
    serving.add_argument('--port', type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    try:
        if args.command == 'train':
            train(args.base, args.output, read_examples(args.examples), args.epochs)
        else:
            if not 1024 <= args.port <= 65535:
                raise ValueError('Choose a local port from 1024 to 65535.')
            with HTTPServer(('127.0.0.1', args.port), TutorRequest) as server:
                server.answer = infer(args.base, args.adapter)
                print(f'Local AI connection: http://127.0.0.1:{args.port}/v1 · model {MODEL}', flush=True)
                server.serve_forever()
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f'{error}\n')
    except KeyboardInterrupt:
        print('\nLocal tutor stopped.')


if __name__ == '__main__':
    main()
