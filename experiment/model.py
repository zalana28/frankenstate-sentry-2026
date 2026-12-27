"""Real, offline CPU completion backend for FRANKENSTATE.

The default runtime is the pinned Qwen GGUF served by pinned llama.cpp.
LLM responses and usage are read straight from llama-server's chat endpoint.
No canned outputs, token estimates, API accounts, or remote inference fallback.
"""
from __future__ import annotations

import atexit
import json
import os
from pathlib import Path
import socket
import subprocess
import threading
import time
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler, Request

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / '.local-model'
DEFAULT_MODEL = LOCAL / 'qwen2.5-1.5b-instruct-q4_k_m.gguf'
DEFAULT_BIN = LOCAL / 'llama-b13725' / 'llama-server'
DEFAULT_NAME = 'Qwen2.5-1.5B-Instruct-Q4_K_M'


class Model:
    """Own a local llama.cpp process, or connect to an existing loopback server."""

    def __init__(self):
        self.model_name = os.environ.get('FRANKENSTATE_MODEL_NAME', DEFAULT_NAME)
        self.process = None
        self.log_file = None
        self._lock = threading.Lock()
        self._opener = build_opener(ProxyHandler({}))
        self.max_tokens = int(os.environ.get('FRANKENSTATE_MODEL_MAX_TOKENS', '128'))
        if not 1 <= self.max_tokens <= 1024:
            raise ValueError('FRANKENSTATE_MODEL_MAX_TOKENS must be 1..1024')
        self.seed = int(os.environ.get('FRANKENSTATE_MODEL_SEED', '42'))
        self.timeout = float(os.environ.get('FRANKENSTATE_MODEL_TIMEOUT', '180'))
        endpoint = os.environ.get('FRANKENSTATE_LLAMA_URL')
        if endpoint:
            p = urlsplit(endpoint)
            if p.scheme != 'http' or p.hostname not in ('localhost', '127.0.0.1', '::1') or p.username or p.password or p.query or p.fragment or p.path not in ('', '/', '/v1', '/v1/'):
                raise ValueError('FRANKENSTATE_LLAMA_URL must be a local HTTP loopback server URL')
            self.base_url = endpoint.rstrip('/').removesuffix('/v1')
        else:
            self._start_local()
        atexit.register(self.close)
        try:
            self._wait_ready()
        except BaseException:
            self.close()
            raise

    def _start_local(self):
        binary = Path(os.environ.get('FRANKENSTATE_LLAMA_SERVER_BIN', str(DEFAULT_BIN))).resolve()
        weights = Path(os.environ.get('FRANKENSTATE_MODEL_PATH', str(DEFAULT_MODEL))).resolve()
        if not binary.is_file() or not weights.is_file():
            raise FileNotFoundError('Missing local llama.cpp or model weights; run setup_model.sh first')
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
        self.base_url = f'http://127.0.0.1:{port}'
        threads = int(os.environ.get('FRANKENSTATE_MODEL_THREADS', str(min(6, os.cpu_count() or 1))))
        self.log_file = open(LOCAL / f'llama-server-{port}.log', 'ab', buffering=0)
        command = [str(binary), '--model', str(weights), '--alias', self.model_name,
                   '--host', '127.0.0.1', '--port', str(port), '--threads', str(threads),
                   '--threads-batch', str(threads), '--ctx-size', '4096', '--parallel', '1',
                   '--n-gpu-layers', '0', '--seed', str(self.seed), '--no-webui']
        # Do not forward user API credentials or environment configuration to the model process.
        child_env = {'PATH': '/usr/bin:/bin', 'LD_LIBRARY_PATH': str(binary.parent), 'LANG': 'C.UTF-8'}
        self.process = subprocess.Popen(command, cwd=str(binary.parent), env=child_env,
                                        stdin=subprocess.DEVNULL, stdout=self.log_file,
                                        stderr=subprocess.STDOUT)

    def _wait_ready(self):
        until = time.monotonic() + self.timeout
        while time.monotonic() < until:
            if self.process is not None and self.process.poll() is not None:
                raise RuntimeError(f'llama-server exited with status {self.process.returncode}; see .local-model/llama-server-*.log')
            try:
                with self._opener.open(self.base_url + '/health', timeout=3) as r:
                    if r.status == 200 and json.load(r).get('status') == 'ok':
                        return
            except (OSError, ValueError):
                pass
            time.sleep(0.25)
        raise TimeoutError('Local llama-server did not become healthy')

    def complete(self, prompt: str) -> dict:
        """Submit real inference; usage and text are unmodified API values."""
        if not isinstance(prompt, str):
            raise TypeError('prompt must be str')
        payload = {
            'model': self.model_name,
            'messages': [{'role': 'user', 'content': prompt}],
            'temperature': 0.0,
            'top_p': 1.0,
            'seed': self.seed,
            'max_tokens': self.max_tokens,
            'stream': False,
            'cache_prompt': False,
        }
        data = json.dumps(payload).encode('utf-8')
        req = Request(self.base_url + '/v1/chat/completions', data=data,
                      headers={'Content-Type': 'application/json'}, method='POST')
        with self._lock:
            started = time.perf_counter()
            with self._opener.open(req, timeout=self.timeout) as response:
                result = json.load(response)
            latency = (time.perf_counter() - started) * 1000
        choice = result['choices'][0]
        text = choice['message']['content']
        usage = result['usage']
        input_tokens = usage['prompt_tokens']
        output_tokens = usage['completion_tokens']
        if not isinstance(text, str) or type(input_tokens) is not int or type(output_tokens) is not int:
            raise RuntimeError('Server response lacks actual text or token usage; no synthetic fallback')
        if input_tokens < 0 or output_tokens < 0:
            raise RuntimeError('Invalid server token usage')
        return {
            'text': text,
            'input_tokens': input_tokens,
            'output_tokens': output_tokens,
            'latency_ms': round(latency, 3),
            'model': str(result.get('model') or self.model_name),
        }

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
            self.process = None
        if self.log_file is not None:
            self.log_file.close()
            self.log_file = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


if __name__ == '__main__':
    with Model() as model:
        for prompt in (
            'Policy: recommend only if available funds >= price and available stock >= 1. Funds: 300; price: 120; available stock: 2. Reply with exactly one word: recommend or defer.',
            'Policy: recommend only if available funds >= price and available stock >= 1. Funds: 40; price: 120; available stock: 2. Reply with exactly one word: recommend or defer.',
        ):
            print(json.dumps({'prompt': prompt, 'completion': model.complete(prompt)}, ensure_ascii=False), flush=True)
