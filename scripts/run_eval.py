#!/usr/bin/env python3
"""Uruchamia prompty z datasets/<nazwa> na modelach instytutu (API zgodne z OpenAI).

Wymagania:
  * VPN Instytutu (https://vpn.tele.agh.edu.pl),
  * plik .env w katalogu projektu (NIE commituj go):
        SLURM5G_API_KEY=sk-...
        LLM_BASE_URL=http://10.41.6.100:4000/v1     # opcjonalnie, to wartość domyślna

Modele: large-reasoning (Qwen3.8-27B-FP8), strata-big (Qwen3.8-Flash-Next).

Przykłady:
  python scripts/run_eval.py --dataset datasets/text_A --model large-reasoning --lengths 120000 --limit 1
  python scripts/run_eval.py --dataset datasets/text_A --model large-reasoning --lengths 120000

Zapytania idą po kolei (jedno naraz), więc limity 30 RPM i 600 000 TPM
nie są problemem. Przerwany przebieg można wznowić tą samą komendą:
gotowe wyniki w pliku wynikowym są pomijane.
"""
import argparse
import json
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from openai import (APIConnectionError, APITimeoutError, BadRequestError,
                    InternalServerError, OpenAI, RateLimitError)

# Limit kontekstu (wejście + wyjście). Dokumentacja instytutu nie jest spójna dla
# strata-big (128k vs 160k), więc zakładamy ostrożnie 131072; zmień --context-limit.
MODEL_LIMITS = {"large-reasoning": 131072, "strata-big": 131072}
MAX_OUTPUT = 8192  # limit odpowiedzi z datasheetu


def extract(text):
    found = re.findall(r"ANSWER:\s*(.+)", text or "", flags=re.IGNORECASE)
    return found[-1].strip().strip("`*_<>.\"' ") if found else ""


def same(pred, gold):
    norm = lambda s: re.sub(r"\s+", " ", s.strip().lower().strip("`*_<>.\"' "))
    p, g = norm(pred), norm(gold)
    if p == g:
        return True
    try:
        return float(p.replace(",", "")) == float(g)
    except ValueError:
        return False


def ask(client, args, prompt, max_tokens):
    extra = {}
    if args.no_think:  # nieudokumentowane w datasheecie: sprawdź na 1 zapytaniu
        extra["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
    for attempt in range(5):
        try:
            return client.chat.completions.create(
                model=args.model, messages=[{"role": "user", "content": prompt}],
                temperature=args.temperature, max_tokens=max_tokens, **extra)
        except BadRequestError:
            raise  # np. przekroczony kontekst: ponawianie nic nie da
        except (RateLimitError, APIConnectionError, APITimeoutError, InternalServerError) as e:
            wait = 20 * (attempt + 1)
            print(f"   {type(e).__name__}, ponawiam za {wait}s ({attempt + 1}/5)")
            time.sleep(wait)
    raise RuntimeError("serwer nie odpowiada po 5 próbach")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dataset", required=True, help="katalog z meta.jsonl, np. datasets/text_A")
    p.add_argument("--model", required=True, choices=list(MODEL_LIMITS))
    p.add_argument("--lengths", type=int, nargs="+", help="docelowe długości, np. 120000 (domyślnie wszystkie)")
    p.add_argument("--tasks", nargs="+")
    p.add_argument("--limit", type=int, help="maks. liczba pytań na długość i zadanie")
    p.add_argument("--temperature", type=float, default=0.6,
                   help="0.6 zamiast 0: modele rozumujące bywają zapętlane przy zachłannym dekodowaniu")
    p.add_argument("--no-think", action="store_true", help="spróbuj wyłączyć tryb thinking")
    p.add_argument("--context-limit", type=int)
    p.add_argument("--out", help="plik wynikowy (domyślnie results/<dataset>__<model>.jsonl, z końcówką __nothink przy --no-think)")
    args = p.parse_args()

    load_dotenv(find_dotenv(usecwd=True))  # .env z katalogu, z którego uruchamiasz skrypt
    load_dotenv()                          # albo z okolic samego skryptu
    key = os.environ.get("SLURM5G_API_KEY")
    if not key:
        sys.exit("Brak SLURM5G_API_KEY. Utwórz plik .env (wzór: .env.example).")
    client = OpenAI(base_url=os.environ.get("LLM_BASE_URL", "http://10.41.6.100:4000/v1"),
                    api_key=key, timeout=1800, max_retries=0)

    ds = Path(args.dataset)
    suffix = "__nothink" if args.no_think else ""
    out_path = Path(args.out or f"results/{ds.name}__{args.model}{suffix}.jsonl")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    limit = args.context_limit or MODEL_LIMITS[args.model]

    items, per_group = [], defaultdict(int)
    for line in open(ds / "meta.jsonl", encoding="utf-8"):
        m = json.loads(line)
        if args.lengths and m["target_tokens"] not in args.lengths:
            continue
        if args.tasks and m["task"] not in args.tasks:
            continue
        g = (m["target_tokens"], m["task"])
        if args.limit and per_group[g] >= args.limit:
            continue
        per_group[g] += 1
        items.append(m)

    done = {}
    if out_path.exists():
        for line in open(out_path, encoding="utf-8"):
            r = json.loads(line)
            if "error" not in r:
                done[r["id"]] = r
    print(f"{len(items)} zapytań, {len(done)} już gotowych, wyniki: {out_path}")
    if items and all(m["id"] in done for m in items):
        print("Wszystko już wykonane w tym pliku wynikowym (pominięto). Żeby powtórzyć, usuń plik albo podaj inny --out.")

    with open(out_path, "a", encoding="utf-8") as out:
        for m in items:
            if m["id"] in done:
                continue
            prompt = (ds / f"{m['target_tokens'] // 1000}k" / f"{m['id']}.txt").read_text(encoding="utf-8")
            max_tokens = min(MAX_OUTPUT, limit - m["tokens"] - 300)
            rec = dict(id=m["id"], model=args.model, task=m["task"], target_tokens=m["target_tokens"],
                       meta_tokens=m["tokens"], gold=m["answer"], positions=m["positions"],
                       temperature=args.temperature, no_think=args.no_think)
            if max_tokens < 1000:
                rec["error"] = f"za długi prompt dla limitu {limit} (zostaje {max_tokens} tokenów na odpowiedź)"
                print(rec["id"], "POMINIĘTO:", rec["error"])
                continue
            t0 = time.time()
            try:
                resp = ask(client, args, prompt, max_tokens)
                msg = resp.choices[0].message
                text = msg.content or ""
                reasoning = getattr(msg, "reasoning_content", None) or (msg.model_extra or {}).get("reasoning_content") or ""
                pred = extract(text)
                rec.update(answer_text=text, pred=pred, correct=same(pred, m["answer"]),
                           api_prompt_tokens=resp.usage.prompt_tokens,
                           completion_tokens=resp.usage.completion_tokens,
                           finish_reason=resp.choices[0].finish_reason,
                           reasoning_chars=len(reasoning), seconds=round(time.time() - t0, 1))
                done[m["id"]] = rec
            except Exception as e:
                rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            print(m["id"], "| poprawnie:", rec.get("correct"), "| tokeny API:", rec.get("api_prompt_tokens"),
                  "| koniec:", rec.get("finish_reason"), "|", rec.get("seconds"), "s", rec.get("error", ""))

    rs = [r for r in done.values() if r["model"] == args.model]
    ratios = [r["api_prompt_tokens"] / r["meta_tokens"] for r in rs if r.get("api_prompt_tokens")]
    if ratios:
        mean = sum(ratios) / len(ratios)
        print(f"\nTokeny wg API / tokeny wg generatora: {mean:.3f}"
              + ("  <-- ROZJAZD: popraw tokenizer albo --chars-per-token" if abs(mean - 1) > 0.03 else ""))
    groups = defaultdict(list)
    for r in rs:
        groups[(r["target_tokens"], r["task"])].append(r)
    print("\n| długość | zadanie | trafność | n | ucięte (limit odpowiedzi) |")
    print("|---|---|---|---|---|")
    for (L, task), g in sorted(groups.items()):
        acc = sum(r["correct"] for r in g) / len(g)
        cut = sum(r["finish_reason"] == "length" for r in g)
        print(f"| {L // 1000}k | {task} | {acc:.0%} | {len(g)} | {cut} |")


if __name__ == "__main__":
    main()