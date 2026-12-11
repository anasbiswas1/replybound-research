"""vLLM serving for the executor (an OpenAI-compatible endpoint on a fixed port).

Nothing here names a GPU: the executor is a 4-bit GPTQ checkpoint served in float16, vLLM reads the quantization from
the checkpoint and picks a kernel the card supports, memory is a fraction of the card present, and weights that do
not fit are kept in CPU memory. gpu_info() and kernel_lines() record which card, kernel and offload produced each
output. The chat client passes the sampling settings and a per-request seed on every call, and can return the top
log-probabilities of the first generated token (the score of the ReplyBound reader).
"""
from __future__ import annotations

import math
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import config

FALLBACK_QUANTIZATION = "gptq"   # vLLM's plain GPTQ kernel: tried only if the automatic choice fails to start


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex(("127.0.0.1", port)) == 0


def gpu_info() -> dict:
    try:
        import torch
        if not torch.cuda.is_available():
            return {"gpu": None}
        p = torch.cuda.get_device_properties(0)
        return {"gpu": torch.cuda.get_device_name(0), "capability": f"{p.major}.{p.minor}",
                "memory_gib": round(p.total_memory / 2**30, 2)}
    except Exception as e:
        return {"gpu": None, "why": type(e).__name__}


def offload_gib(executor: str, memory_gib: float | None = None) -> int:
    """GiB of weights kept in CPU memory: what the weights, one full-length sequence and the overhead need beyond
    the card's fraction, rounded up; 0 on any card that holds them."""
    c = config.EXECUTORS[executor]
    mem = memory_gib if memory_gib is not None else gpu_info().get("memory_gib")
    if not mem:
        return 0
    need = (c["weights_gib"] + config.SERVE["max_len"] * c["kv_bytes_per_token"] / 2**30
            + c.get("overhead_gib", config.SERVE["overhead_gib"]))
    return max(0, math.ceil(need - frac(executor) * mem))


def frac(executor: str) -> float:
    """Share of the card vLLM may use: the common value unless the executor sets its own (design log amendment 23)."""
    return config.EXECUTORS[executor].get("frac", config.SERVE["frac"])


def command(executor: str, quantization: str | None = None, memory_gib: float | None = None,
            offload: int | None = None) -> list[str]:
    c = config.EXECUTORS[executor]
    cmd = [sys.executable, "-m", "vllm.entrypoints.openai.api_server", "--model", c["model"],
           "--served-model-name", "agent", "--port", str(config.SERVE["port"]),
           "--gpu-memory-utilization", str(frac(executor)), "--max-model-len", str(config.SERVE["max_len"]),
           "--seed", "0", "--dtype", config.DTYPE]
    q = quantization or config.QUANTIZATION
    if q:
        cmd += ["--quantization", q]
    off = offload_gib(executor, memory_gib) if offload is None else offload
    if off:
        cmd += ["--cpu-offload-gb", str(off), "--enforce-eager"]
    return cmd


def _tail(log: Path, n: int = 60) -> str:
    return "".join(open(log, errors="replace").readlines()[-n:]) if log.exists() else "(no log)"


def _launch(executor: str, log: Path, quantization: str | None, timeout: int,
            offload: int | None = None) -> subprocess.Popen:
    cmd = command(executor, quantization, offload=offload)
    print("launching:", " ".join(cmd), flush=True)
    env = dict(os.environ)
    env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    proc = subprocess.Popen(cmd, stdout=open(log, "w"), stderr=subprocess.STDOUT, env=env)
    proc.quantization_forced = quantization
    proc.offload_gib = offload_gib(executor) if offload is None else offload
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            raise RuntimeError(f"{executor}: vLLM exited early (code {proc.returncode})\n{_tail(log)}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{config.SERVE['port']}/v1/models", timeout=3) as r:
                if r.status == 200:
                    print(f"{executor}: up after {time.time() - t0:.0f} s")
                    return proc
        except Exception:
            time.sleep(5)
    proc.kill()
    raise RuntimeError(f"{executor}: vLLM did not come up in {timeout} s\n{_tail(log)}")


def start(executor: str, log_dir: str = "/content", timeout: int = 1800) -> subprocess.Popen | None:
    """Starts the server with the kernel vLLM chooses for this card; if that fails to start, tries once more with the
    plain GPTQ kernel. proc.quantization_forced says which ran."""
    log = Path(log_dir) / "vllm_server.log"
    if port_open(config.SERVE["port"]):
        print(f"server already on port {config.SERVE['port']}")
        return None
    fallback = "awq" if "awq" in config.EXECUTORS[executor]["model"].lower() else FALLBACK_QUANTIZATION
    attempts = [(None, None)] if config.QUANTIZATION else [(None, None), (fallback, None)]
    spill = config.EXECUTORS[executor].get("fallback_offload_gib")
    if spill and offload_gib(executor) == 0:     # last try: part of the weights in CPU memory (amendment 23)
        attempts.append((None, spill))
    for k, (q, off) in enumerate(attempts):
        try:
            return _launch(executor, log, q, timeout, off)
        except RuntimeError as e:
            if k + 1 == len(attempts) or "exited early" not in str(e):
                raise
            shutil.copy(log, log.with_name("vllm_server_automatic.log"))
            nq, noff = attempts[k + 1]
            print(f"the server did not start; last lines:\n{_tail(log, 15)}\n"
                  f"retrying with quantization {nq or 'as read from the checkpoint'} and "
                  f"{noff or 0} GiB of the weights in CPU memory", flush=True)


def stop(proc: subprocess.Popen | None):
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
    subprocess.run(["pkill", "-f", f"api_server.*--port {config.SERVE['port']}"], capture_output=True)
    t0 = time.time()
    while port_open(config.SERVE["port"]) and time.time() - t0 < 60:
        time.sleep(2)


def kernel_lines(log_path: str, limit: int = 6) -> list[str]:
    text = Path(log_path).read_text(errors="replace") if Path(log_path).exists() else ""
    keep = []
    for line in text.splitlines():
        low = line.lower()
        if "initializing a v1 llm engine" in low:
            continue
        if ("using" in low and "kernel" in low) or "offload" in low:
            msg = line.split("] ", 1)[-1].strip()[:240]
            if msg not in keep:
                keep.append(msg)
        if len(keep) >= limit:
            break
    return keep


def kv_capacity(log_path: str) -> dict:
    text = Path(log_path).read_text() if Path(log_path).exists() else ""
    out = {}
    m = re.findall(r"GPU KV cache size:\s*([\d,]+)\s*tokens", text)
    if m:
        out["kv_tokens"] = int(m[-1].replace(",", ""))
    m = re.findall(r"Maximum concurrency for ([\d,]+) tokens per request:\s*([\d.]+)x", text)
    if m:
        out["max_len"], out["concurrency"] = int(m[-1][0].replace(",", "")), float(m[-1][1])
    return out


class ChatClient:
    """Chat completions against the served executor. `seed` makes a sample reproducible; `sampling` holds temperature
    and top_p; `top_logprobs` > 0 returns the log-probabilities of the most likely first tokens, and with `all_positions` those of
    every generated position (the reasoning reader reads the token after "Answer:")."""

    def __init__(self, timeout: float = 600.0, port: int | None = None):
        from openai import OpenAI
        self.client = OpenAI(base_url=f"http://127.0.0.1:{port or config.SERVE['port']}/v1", api_key="local",
                             timeout=timeout, max_retries=2)

    def chat(self, messages: list[dict], max_tokens: int, seed: int, sampling: dict | None = None,
             top_logprobs: int = 0, all_positions: bool = False) -> dict:
        s = dict(sampling or config.GREEDY)
        kw = {"logprobs": True, "top_logprobs": top_logprobs} if top_logprobs else {}
        r = self.client.chat.completions.create(model="agent", messages=messages, max_tokens=max_tokens, seed=seed,
                                                temperature=s["temperature"], top_p=s.get("top_p", 1.0), **kw)
        ch = r.choices[0]
        first, positions = [], []
        if top_logprobs and ch.logprobs is not None and ch.logprobs.content:
            first = [[t.token, float(t.logprob)] for t in ch.logprobs.content[0].top_logprobs]
            if all_positions:
                positions = [[p.token, [[t.token, float(t.logprob)] for t in p.top_logprobs]] for p in ch.logprobs.content]
        out = {"text": ch.message.content or "", "finish": ch.finish_reason, "top_logprobs": first,
               "prompt_tokens": int(r.usage.prompt_tokens or 0), "completion_tokens": int(r.usage.completion_tokens or 0)}
        if all_positions:
            out["positions"] = positions
        return out


def is_request_error(e: Exception) -> bool:
    """True for an HTTP 400 (the request itself is refused, in practice a conversation longer than the context),
    which is recorded as the outcome of the call; False for connection failures and timeouts, which are retried."""
    try:
        import openai
        if isinstance(e, openai.BadRequestError):
            return True
        if isinstance(e, (openai.APIConnectionError, openai.APITimeoutError, openai.InternalServerError)):
            return False
    except ImportError:
        pass
    return "context length" in str(e).lower() or "maximum model length" in str(e).lower()
