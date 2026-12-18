"""Client for SubQ Savant 1.4 (4M context + caching + vision) and SubQ Snap 1.3."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from .config import SAVANT_MODEL, SNAP_MODEL, SUBQ_BASE_URL, get_api_key


def sha256_json(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf8")).hexdigest()


def encode_image_b64(path: Path) -> str:
    data = path.read_bytes()
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def call_savant(
    system_prompt: str,
    user_text: str,
    schema_name: str,
    json_schema: dict,
    images: Optional[List[Dict[str, str]]] = None,
    reasoning_effort: str = "low",
    max_tokens: int = 65536,
    prompt_cache_key: Optional[str] = None,
    timeout_s: float = 600.0,
    max_attempts: int = 120,
) -> dict:
    """Call SubQ Savant 1.4 with strict JSON schema, optional page images, and caching."""
    key = get_api_key()
    if not key:
        raise RuntimeError("SUBQ_API_KEY is not configured")

    content: Any
    if images:
        parts: List[dict] = [{"type": "text", "text": user_text}]
        for img in images:
            parts.append({"type": "text", "text": img["label"]})
            parts.append({"type": "image_url", "image_url": {"url": img["data_url"]}})
        content = parts
    else:
        content = user_text

    body: Dict[str, Any] = {
        "model": SAVANT_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": content},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": json_schema,
            },
        },
        "max_tokens": max_tokens,
        "reasoning_effort": reasoning_effort,
        "stream": True,
    }
    if prompt_cache_key:
        body["prompt_cache_key"] = prompt_cache_key

    req_hash = sha256_json(body)
    t0 = time.monotonic()
    started = datetime.now(timezone.utc).isoformat()
    last_err = ""

    timeout = httpx.Timeout(connect=30.0, write=300.0, read=600.0, pool=30.0)
    with httpx.Client(timeout=timeout) as client:
        for attempt in range(1, max_attempts + 1):
            print(f"[savant] attempt {attempt}/{max_attempts} streaming ...", flush=True)
            try:
                content_parts: List[str] = []
                finish_reason = None
                usage: Dict[str, Any] = {}
                model_used = SAVANT_MODEL
                first_byte_at = None

                with client.stream(
                    "POST",
                    f"{SUBQ_BASE_URL}/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json=body,
                ) as resp:
                    if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_attempts:
                        err_body = resp.read().decode("utf8", errors="replace")[:400]
                        retry_after = resp.headers.get("Retry-After")
                        m_wait = re.search(r"try again in (\d+)s", err_body, flags=re.I)
                        if retry_after and retry_after.isdigit():
                            wait_s = int(retry_after) + 2
                        elif m_wait:
                            wait_s = int(m_wait.group(1)) + 3
                        else:
                            wait_s = min(60, 8 * attempt)
                        wait_s = max(5, min(90, wait_s))
                        last_err = f"HTTP {resp.status_code}: {err_body}"
                        print(f"[savant] {last_err} -> sleeping {wait_s}s", flush=True)
                        time.sleep(wait_s)
                        continue

                    if not resp.is_success:
                        err_body = resp.read().decode("utf8", errors="replace")[:500]
                        raise RuntimeError(f"Savant HTTP {resp.status_code}: {err_body}")

                    for line in resp.iter_lines():
                        if not line:
                            continue
                        if not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            break
                        chunk = json.loads(data_str)
                        if first_byte_at is None:
                            first_byte_at = round(time.monotonic() - t0, 2)
                            print(f"[savant] first SSE chunk at {first_byte_at}s", flush=True)
                        if chunk.get("model"):
                            model_used = chunk["model"]
                        if chunk.get("usage"):
                            usage = chunk["usage"]
                        for ch in chunk.get("choices") or []:
                            delta = ch.get("delta") or {}
                            if delta.get("content"):
                                content_parts.append(delta["content"])
                            if ch.get("finish_reason"):
                                finish_reason = ch["finish_reason"]

                if finish_reason != "stop":
                    raise RuntimeError(
                        f"Savant incomplete finish_reason={finish_reason!r} usage={usage}"
                    )
                raw_content = "".join(content_parts)
                parsed = json.loads(raw_content)
                pt_details = usage.get("prompt_tokens_details") or {}
                ct_details = usage.get("completion_tokens_details") or {}
                return {
                    "parsed": parsed,
                    "raw_text": raw_content,
                    "model": model_used,
                    "started_utc": started,
                    "elapsed_s": round(time.monotonic() - t0, 2),
                    "ttft_s": first_byte_at,
                    "attempts": attempt,
                    "prompt_tokens": usage.get("prompt_tokens", 0),
                    "cached_tokens": pt_details.get("cached_tokens", 0),
                    "completion_tokens": usage.get("completion_tokens", 0),
                    "reasoning_tokens": ct_details.get("reasoning_tokens", 0),
                    "request_sha256": req_hash,
                    "response_sha256": sha256_json(parsed),
                }
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                print(f"[savant] transport error: {last_err}", flush=True)
                if attempt == max_attempts:
                    raise RuntimeError(
                        f"Savant transport error after {attempt} attempts: {last_err}"
                    ) from exc
                time.sleep(min(30, 4 * attempt))
                continue

    raise RuntimeError(f"Savant exhausted retries: {last_err}")


def call_snap_noul(
    state_text: str,
    instructions: str,
    true_criteria: str = "The firmware snippet triggers or lacks the workaround for the cited silicon erratum or register rule.",
    false_criteria: str = "The firmware already satisfies the rule, or the cited erratum/register does not apply.",
    timeout_s: float = 45.0,
) -> dict:
    """Call SubQ Snap 1.3 Decisions API (/v1/systemone) for calibrated binary verification."""
    key = get_api_key()
    if not key:
        raise RuntimeError("SUBQ_API_KEY is not configured")

    body = {
        "model": SNAP_MODEL,
        "state": state_text,
        "questions": {
            "verify": {
                "type": "noul",
                "instructions": instructions,
                "criteria": {
                    "true": true_criteria,
                    "false": false_criteria,
                },
            }
        },
    }
    t0 = time.monotonic()
    last_err = ""
    with httpx.Client(timeout=timeout_s) as client:
        for attempt in range(1, 4):
            try:
                resp = client.post(
                    f"{SUBQ_BASE_URL}/systemone",
                    headers={"Authorization": f"Bearer {key}"},
                    json=body,
                )
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                    last_err = f"Snap HTTP {resp.status_code}: {resp.text[:200]}"
                    time.sleep(2 * attempt)
                    continue
                if not resp.is_success:
                    raise RuntimeError(f"Snap HTTP {resp.status_code}: {resp.text[:400]}")
                raw = resp.json()
                return {
                    "raw": raw,
                    "elapsed_s": round(time.monotonic() - t0, 2),
                }
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if attempt == 3:
                    raise RuntimeError(last_err) from exc
                time.sleep(2 * attempt)
    raise RuntimeError(last_err)
