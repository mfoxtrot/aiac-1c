#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Граница контекста ЗАПОЛНЕННЫМ промптом (День 26).

Предыдущий замер (bench.py ctx) подавал короткий промпт при большом num_ctx —
KV-выделение ленивое, падения не было даже у 32b на 128k. Здесь промпт
реально заполняет окно: ~24k токенов при num_ctx=32768 — настоящее давление
на память (KV 32b на 24k ~ 12-13 ГБ + веса 19 ГБ ~ предел 32 ГБ RAM).

Запуск: python boundary_ctx.py
"""

import json
import sys
import time
import urllib.request

BASE = "http://localhost:11434"
CASES = [("qwen3:14b", 32768), ("qwen3:32b", 32768)]

BODY = "\n".join(
    "Пункт %04d: в проекте «Северный ветер» зафиксировано решение номер %d, "
    "связанное с инфраструктурой, сроками и ограничениями поставки."
    % (i, i) for i in range(1, 2401)
)

PROMPT = ("Ниже протокол решений проекта. Прочитай его целиком.\n\n" + BODY +
          "\n\nВопрос: перечисли номера первых трёх пунктов протокола.")


def gen(model, prompt, num_ctx, num_predict):
    payload = {"model": model, "prompt": prompt, "stream": False,
               "options": {"num_predict": num_predict, "num_ctx": num_ctx,
                           "temperature": 0.6}}
    req = urllib.request.Request(
        BASE + "/api/generate", data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read().decode("utf-8"))
    return body, time.monotonic() - t0


def main():
    print("объём промпта: %d символов (~оценка)" % len(PROMPT))
    for model, ctx in CASES:
        try:
            body, wall = gen(model, PROMPT, ctx, 30)
            pe = body.get("prompt_eval_count", 0)
            ped = body.get("prompt_eval_duration", 0) or 1
            ev = body.get("eval_count", 0)
            ed = body.get("eval_duration", 0) or 1
            print("%s num_ctx=%d: OK | wall=%ss | промпт %d ток @ %d ток/с | "
                  "генерация %d ток @ %.2f ток/с | done=%s"
                  % (model, ctx, round(wall, 1), pe, round(pe / (ped / 1e9)),
                     ev, ev / (ed / 1e9), body.get("done")))
        except Exception as e:
            print("%s num_ctx=%d: FAIL | %s: %s" % (model, ctx, type(e).__name__, e))
    print("BOUNDARY CTX DONE")


if __name__ == "__main__":
    sys.exit(main())
