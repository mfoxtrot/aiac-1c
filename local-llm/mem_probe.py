#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Системная RAM во время генерации (День 26).

RSS процесса ollama* не показателен: веса модели mmap-ятся с диска и живут
в standby-списке Windows. Честный замер — used RAM всей системы
(TotalVisibleMemorySize - FreePhysicalMemory) до загрузки и пиком во время
генерации, плюс commit charge и `ollama ps` (внутренний размер, сплит CPU/GPU).

Только stdlib. Запуск: python mem_probe.py
"""

import json
import os
import subprocess
import threading
import time
import urllib.request

BASE = "http://localhost:11434"
MODELS = ["qwen3:0.6b", "qwen3:4b", "qwen3:8b", "qwen3:14b", "qwen3:32b"]
PROMPT = ("Напиши развёрнутый рассказ (8-10 предложений) о том, как устроено "
          "контекстное окно языковой модели и почему длинный диалог дорожает.")


def gen(model, n):
    payload = {"model": model, "prompt": PROMPT, "stream": False,
               "keep_alive": 0,  # выгрузка сразу после ответа — изоляция прогонов
               "options": {"num_predict": n, "temperature": 0.6}}
    req = urllib.request.Request(
        BASE + "/api/generate", data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3600) as r:
        return json.loads(r.read().decode("utf-8"))


def sys_mem():
    cmd = ("(Get-CimInstance Win32_OperatingSystem) | ForEach-Object { "
           "$_.TotalVisibleMemorySize.ToString() + ' ' + "
           "$_.FreePhysicalMemory.ToString() + ' ' + "
           "$_.TotalVirtualMemorySize.ToString() + ' ' + "
           "$_.FreeVirtualMemory }")
    p = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                       capture_output=True, text=True, timeout=30)
    t, f, tv, fv = [float(x) for x in p.stdout.split()]
    return {"total_gb": t / 1048576.0, "free_gb": f / 1048576.0,
            "used_gb": (t - f) / 1048576.0, "commit_gb": (tv - fv) / 1048576.0}


def probe_model(model):
    tokens = 100 if "32b" in model else 300
    # изоляция: выгрузить ВСЕ загруженные модели, не только текущую
    ps = subprocess.run(["ollama", "ps"], capture_output=True, text=True,
                        timeout=60).stdout
    for line in ps.splitlines()[1:]:
        name = line.split()[0] if line.split() else ""
        if name:
            subprocess.run(["ollama", "stop", name], capture_output=True)
    time.sleep(5)
    before = sys_mem()
    state = {"base": None, "peak": None}

    def sampler():
        while not state.get("stop"):
            m = sys_mem()
            if state["base"] is None:
                state["base"] = m
            if state["peak"] is None or m["used_gb"] > state["peak"]["used_gb"]:
                state["peak"] = m
            time.sleep(1)

    result = {}
    sampler_th = threading.Thread(target=sampler, daemon=True)
    sampler_th.start()
    th = threading.Thread(
        target=lambda: result.update(r=gen(model, tokens)), daemon=True)
    th.start()
    # через 8 с модель загружена и генерирует — снимаем ollama ps в моменте
    time.sleep(8)
    ps = subprocess.run(["ollama", "ps"], capture_output=True, text=True,
                        timeout=60).stdout
    th.join()
    state["stop"] = True
    sampler_th.join(timeout=3)
    r = result["r"]
    ev = r.get("eval_count", 0)
    ed = r.get("eval_duration", 0) or 1
    row = [l for l in ps.splitlines() if l.startswith(model.split(":")[0])]
    print("=== %s ===" % model)
    print("used RAM: до %.1f ГБ -> пик %.1f ГБ (дельта %+.1f ГБ); commit пик %.1f ГБ"
          % (before["used_gb"], state["peak"]["used_gb"],
             state["peak"]["used_gb"] - before["used_gb"],
             state["peak"]["commit_gb"]))
    print("генерация: %d токенов = %.2f ток/с"
          % (ev, ev / (ed / 1e9)))
    print("ollama ps: %s" % (row[0].strip() if row else "?"))


def main():
    for m in MODELS:
        probe_model(m)
    print("MEM PROBE DONE")


if __name__ == "__main__":
    main()
