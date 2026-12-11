"""Model-call store and parallel runner (notebook 02 onward).

Every call is stored once under a key made from what determines its output: the model, the prompt version, the
kind of call, the messages, the token limit, the seed, the sampling settings and the number of log-probabilities
asked for. A call whose key is already on disk is served from the store, so a notebook stopped part-way resumes
where it stopped and a re-run makes no new calls. An HTTP 400 (the request itself refused, in practice a prompt longer
than the context) is stored as the outcome of that call; connection failures and time-outs are retried and never
stored. The runner counts calls requested, served from the store, newly made and failed, with their tokens and time.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

import config


@dataclass
class Job:
    kind: str                       # paraphrase | planner | policy | reader | smoke
    messages: list
    max_tokens: int
    seed: int = 0
    sampling: dict = field(default_factory=lambda: dict(config.GREEDY))
    top_logprobs: int = 0
    tag: str = ""                   # caller's label (scenario id, unit id); not part of the key
    all_positions: bool = False     # log-probabilities of every generated position (part of the key only when set)


def key_of(model: str, job: Job) -> str:
    d = {"model": model, "prompt_version": config.PROMPT_VERSION, "kind": job.kind, "messages": job.messages,
         "max_tokens": job.max_tokens, "seed": job.seed, "sampling": job.sampling, "top_logprobs": job.top_logprobs}
    if job.all_positions:
        d["all_positions"] = True
    blob = json.dumps(d, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:24]


class Store:
    def __init__(self, root: Path | None = None):
        self.root = Path(root or config.LLM_STORE)

    def path(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json.gz"

    def load(self, key: str) -> dict | None:
        p = self.path(key)
        if not p.exists():
            return None
        try:
            with gzip.open(p, "rt") as f:
                return json.load(f)
        except Exception:
            return None

    def save(self, rec: dict):
        p = self.path(rec["key"])
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        with gzip.open(tmp, "wt") as f:
            json.dump(rec, f)
        os.replace(tmp, p)


def _request_error(e: Exception) -> bool:
    try:
        import openai
        if isinstance(e, openai.BadRequestError):
            return True
        if isinstance(e, (openai.APIConnectionError, openai.APITimeoutError, openai.InternalServerError)):
            return False
    except ImportError:
        pass
    return "context length" in str(e).lower() or "maximum model length" in str(e).lower()


class Runner:
    """get(job) returns the stored record of one call, making the call if the store lacks it; run(jobs) does so for
    a batch in parallel and returns the records in job order (None where a call failed after its retries)."""

    def __init__(self, client, model: str, store: Store | None = None, workers: int | None = None):
        self.client, self.model = client, model
        self.store = store or Store()
        self.workers = workers or config.WORKERS
        self.read_workers = max(self.workers, 32)       # threads: stored calls are read from Drive in parallel; vLLM
        #                                                 queues new calls beyond its own batch
        self.lock = threading.Lock()
        self.counts = {}
        self._inflight: dict[str, threading.Event] = {}

    def _count(self, kind: str, **kw):
        with self.lock:
            c = self.counts.setdefault(kind, {"requested": 0, "served": 0, "made": 0, "failed": 0, "refused": 0,
                                              "prompt_tokens": 0, "completion_tokens": 0, "seconds": 0.0})
            for k, v in kw.items():
                c[k] += v

    def get(self, job: Job) -> dict:
        key = key_of(self.model, job)
        self._count(job.kind, requested=1)
        rec = self.store.load(key)                      # read outside the lock: stored calls are served in parallel
        if rec is not None:
            self._count(job.kind, served=1)
            return rec
        with self.lock:
            ev = self._inflight.get(key)
            owner = ev is None
            if owner:
                ev = self._inflight[key] = threading.Event()
        if not owner:
            ev.wait()
            rec = self.store.load(key)
            if rec is None:
                raise RuntimeError(f"call {key} was not stored by the thread that made it")
            self._count(job.kind, served=1)
            return rec
        try:
            rec = self.store.load(key)                  # another thread may have stored it in the meantime
            if rec is not None:
                self._count(job.kind, served=1)
                return rec
            t0 = time.time()
            try:
                out = (self.client.chat(job.messages, job.max_tokens, job.seed, job.sampling, job.top_logprobs, True)
                       if job.all_positions else
                       self.client.chat(job.messages, job.max_tokens, job.seed, job.sampling, job.top_logprobs))
                refused = ""
            except Exception as e:
                if not _request_error(e):
                    raise
                out = {"text": "", "finish": "refused", "top_logprobs": [], "prompt_tokens": 0, "completion_tokens": 0}
                refused = f"{type(e).__name__}: {str(e)[:300]}"
            rec = {"key": key, "model": self.model, "kind": job.kind, "prompt_version": config.PROMPT_VERSION,
                   "seed": job.seed, "max_tokens": job.max_tokens, "sampling": job.sampling,
                   "top_logprobs_asked": job.top_logprobs, "messages": job.messages, **out, "refused": refused,
                   "seconds": round(time.time() - t0, 3)}
            self.store.save(rec)
            self._count(job.kind, made=1, refused=int(bool(refused)), prompt_tokens=rec["prompt_tokens"],
                        completion_tokens=rec["completion_tokens"], seconds=rec["seconds"])
            return rec
        except Exception:
            self._count(job.kind, failed=1)
            raise
        finally:
            with self.lock:
                self._inflight.pop(key, None)
            ev.set()

    def run(self, jobs: list, label: str = "", retries: int = 2, quiet: bool = False) -> list:
        out: list = [None] * len(jobs)
        failures = []
        t0 = time.time()

        def one(i):
            last = None
            for _ in range(retries + 1):
                try:
                    return i, self.get(jobs[i])
                except Exception as e:  # noqa: BLE001
                    last = e
                    time.sleep(2)
            return i, last

        done = 0
        with ThreadPoolExecutor(max_workers=self.read_workers) as ex:
            for fut in as_completed([ex.submit(one, i) for i in range(len(jobs))]):
                i, res = fut.result()
                if isinstance(res, dict):
                    out[i] = res
                else:
                    failures.append((jobs[i].tag, f"{type(res).__name__}: {str(res)[:200]}"))
                done += 1
                if not quiet and (done % 250 == 0 or done == len(jobs)):
                    c = self.counts.get(jobs[i].kind, {})
                    print(f"  {label}: {done}/{len(jobs)} calls, {time.time() - t0:.0f} s, made {c.get('made', 0)}, "
                          f"served {c.get('served', 0)}", flush=True)
        if failures:
            print(f"  {label}: {len(failures)} failed call(s); first: {failures[:3]}")
        return out

    def snapshot(self) -> dict:
        with self.lock:
            return json.loads(json.dumps(self.counts))


def export(store: Store, keys: list, path: Path):
    """Writes the stored records of `keys` (without their prompts, which the notebook can rebuild) to one gzipped
    JSONL file: the committed copy of every model output a report was computed from."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(path, "wb", mtime=0) as raw:       # mtime 0: the same records give the same bytes
        for k in dict.fromkeys(keys):
            rec = store.load(k)
            if rec is None:
                continue
            rec = {x: v for x, v in rec.items() if x not in ("messages", "seconds")}
            raw.write((json.dumps(rec, sort_keys=True) + "\n").encode())


class ExportRunner:
    """Serves jobs from committed exports only (CPU re-analysis, no executor): run(jobs) returns the exported record
    of each job in job order and raises when one is missing, so a re-analysis never makes or invents a call."""

    def __init__(self, model: str, paths: list):
        self.model = model
        self.recs = {}
        for p in paths:
            with gzip.open(p, "rt") as f:
                for line in f:
                    r = json.loads(line)
                    if r.get("model", model) == model:
                        self.recs[r["key"]] = r

    def run(self, jobs: list, label: str = "", retries: int = 0, quiet: bool = False) -> list:
        out = [self.recs.get(key_of(self.model, j)) for j in jobs]
        missing = sum(r is None for r in out)
        if missing:
            raise KeyError(f"{missing} of {len(jobs)} calls missing from the exports ({label})")
        if not quiet and label:
            print(f"{label}: {len(jobs)} calls served from the exports")
        return out


class ExportFirstRunner:
    """Serves a job from committed exports when they hold it and makes the call through `live` (a Runner) otherwise
    (plan v3, notebook 11 onward): earlier notebooks' planner, policy and reader outputs are reused exactly, and only
    calls that never ran before reach the executor. counts says how many came from each source."""

    def __init__(self, live, paths: list):
        self.live, self.model = live, live.model
        self.exports = ExportRunner(live.model, paths)
        self.counts = {"from_exports": 0, "live": 0}

    @property
    def store(self):
        return self.live.store

    def run(self, jobs: list, label: str = "", retries: int = 2, quiet: bool = False) -> list:
        out = [self.exports.recs.get(key_of(self.model, j)) for j in jobs]
        todo = [i for i, r in enumerate(out) if r is None]
        self.counts["from_exports"] += len(jobs) - len(todo)
        self.counts["live"] += len(todo)
        if todo:
            got = self.live.run([jobs[i] for i in todo], label, retries=retries, quiet=quiet)
            for i, r in zip(todo, got):
                out[i] = r
        elif not quiet and label:
            print(f"{label}: {len(jobs)} calls served from the exports")
        return out

    def snapshot(self) -> dict:
        return {"sources": dict(self.counts), "live": self.live.snapshot()}
