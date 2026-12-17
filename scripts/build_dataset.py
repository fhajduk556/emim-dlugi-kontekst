#!/usr/bin/env python3
"""Generator datasetów do testu "gdzie model gubi informacje".

Idea: szum to PRAWDZIWY tekst (książki) albo PRAWDZIWY kod (repozytorium),
a do środka wstawiamy kilka sztucznych faktów, które trzeba POŁĄCZYĆ,
żeby odpowiedzieć na pytanie. Nic nie jest generowane przez LLM, a poprawna
odpowiedź jest znana z konstrukcji (w kodzie dodatkowo sprawdzana przez
uruchomienie).

Zadania (te same dla tekstu i kodu):
  chain1  1 fakt   (kontrola: samo wyszukanie)
  chain2  2 fakty  (połącz fakty w łańcuch)
  chain3  3 fakty
  agg     4 fakty  (znajdź listę elementów i zsumuj ich wartości)
Do każdego pytania dochodzą wabiki: podobne fakty o innych bohaterach/nazwach.

Przykłady:
  # tekst (katalog z plikami .txt)
  python build_dataset.py --kind text --src books_A --name text_A \
      --lengths 120000 900000 --n 5 --tokenizer Qwen/Qwen3.8-27B-FP8

  # kod (katalog z repozytorium)
  python build_dataset.py --kind code --src cpython/Lib --name code_A \
      --lengths 120000 900000 --n 5 --tokenizer Qwen/Qwen3.8-27B-FP8

  # szybki test bez pobierania tokenizera (liczy ~4 znaki = 1 token):
  python build_dataset.py ... --tokenizer approx

Wynik: <out>/<name>/<długość>/<id>.txt (gotowy prompt do wklejenia/wysłania)
oraz <out>/<name>/meta.jsonl (pytanie, odpowiedź, pozycje faktów, liczba tokenów).
"""
import argparse
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SYL = ["or", "il", "va", "mar", "pen", "kra", "tor", "zel", "hal", "bren", "cal",
       "dor", "quil", "fen", "ost", "ren", "lum", "tas", "ber", "nik", "vor",
       "yla", "sen", "dru", "mel"]
ADJ = ["amber", "brisk", "calm", "dusty", "eager", "faint", "gentle", "hollow",
       "ivory", "jagged", "keen", "lunar", "mellow", "narrow", "opal", "pale",
       "quiet", "rustic", "sable", "tidal", "umber", "vivid", "woven", "zinc"]
NOUN = ["anchor", "beacon", "cinder", "delta", "ember", "falcon", "garnet",
        "harbor", "island", "juniper", "kiln", "ledger", "meadow", "nectar",
        "orchard", "pebble", "quarry", "relay", "signal", "tundra", "lantern",
        "vessel", "willow", "yarrow", "zephyr"]
VERB = ["compute", "derive", "resolve", "estimate", "collect", "gather",
        "assess", "balance"]

TEXT_WRAP = """You will be given a long document and then a question. The answer is not stated in a single sentence: it requires combining several facts that appear in different places in the document. Use only facts stated in the document (they may differ from the real world).

<document>
{context}
</document>

Question: {question}
You may reason briefly, but finish with one final line in the form:
ANSWER: <answer>"""

CODE_WRAP = """You will be given a snapshot of a source code repository (many files, each starting with a line '# ===== FILE: path =====') and then a question. The answer requires reading the code in several different files and combining what they define. Do not guess: trace the definitions.

<repository>
{context}
</repository>

Question: {question}
You may reason briefly, but finish with one final line in the form:
ANSWER: <integer>"""


def cap(s):
    return s[:1].upper() + s[1:]


# ----------------------------------------------------------------- nazwy
class Namer:
    """Wymyśla nazwy, których nie ma w korpusie ani wśród już użytych."""

    def __init__(self, rng, corpus_lower):
        self.rng, self.corpus, self.used = rng, corpus_lower, set()

    def fresh(self, make):
        for _ in range(2000):
            n = make()
            if n.lower() not in self.corpus and n not in self.used:
                self.used.add(n)
                return n
        raise RuntimeError("nie udało się wymyślić unikalnej nazwy")

    def syl(self, k):
        return "".join(self.rng.choice(SYL) for _ in range(k))

    def person(self, first=None):
        f = first or cap(self.syl(2))
        return self.fresh(lambda: f"{f} {cap(self.syl(2))}")

    def town(self):
        return self.fresh(lambda: cap(self.syl(2)) + self.rng.choice(
            ["burg", "mere", "stad", "ford", "hollow", "wick", "by"]))

    def region(self):
        return self.fresh(lambda: cap(self.syl(2)) + "mark")

    def org(self):
        return self.fresh(lambda: cap(self.syl(2)))

    def mod(self):
        return self.fresh(lambda: f"{self.rng.choice(NOUN)}_{self.rng.choice(NOUN)}")

    def func(self):
        return self.fresh(lambda: f"{self.rng.choice(VERB)}_{self.rng.choice(NOUN)}_{self.rng.choice(NOUN)}")

    def const(self):
        return self.fresh(lambda: f"MAX_{self.rng.choice(ADJ)}_{self.rng.choice(NOUN)}".upper())

    def pkg(self):
        return self.fresh(lambda: self.syl(2) + "lib")


# ----------------------------------------------------------------- tekst
def lead(rng, s):
    l = rng.choice(["", "", "It is recorded that ", "Old letters mention that ",
                    "According to local accounts, "])
    if l and s.startswith("The "):
        s = "the " + s[4:]
    return l + s


def text_chain(nm, rng, hops, near_first=None):
    A, B, C, D = nm.person(near_first), nm.person(), nm.town(), nm.region()
    t1 = [f"{A} trained {B}.", f"{B} learned the craft from {A}."]
    t2 = [f"{B} later settled in {C}.", f"{C} became the new home of {B}."]
    t3 = [f"{C} lies in the province of {D}.",
          f"The province of {D} includes the town of {C}."]
    facts, ans, q = [rng.choice(t1)], B, f"Who was trained by {A}?"
    if hops >= 2:
        facts.append(rng.choice(t2))
        ans, q = C, f"In which town did the person trained by {A} eventually settle?"
    if hops >= 3:
        facts.append(rng.choice(t3))
        ans, q = D, f"In which province does the person trained by {A} live?"
    return dict(facts=[lead(rng, f) for f in facts], question=q, answer=ans, anchor=A)


def text_agg(nm, rng):
    G = nm.org()
    ds = [nm.org() for _ in range(3)]
    ns = [rng.randrange(40, 400) for _ in range(3)]
    facts = [f"The Guild of {G} runs three depots: {ds[0]}, {ds[1]} and {ds[2]}."]
    for d, n in zip(ds, ns):
        facts.append(rng.choice([
            f"The {d} depot received {n} crates in the spring shipment.",
            f"{n} crates were delivered to the {d} depot that spring."]))
    q = (f"How many crates in total did the depots of the Guild of {G} "
         f"receive in the spring shipment?")
    return dict(facts=[lead(rng, f) for f in facts], question=q,
                answer=str(sum(ns)), anchor=G)


# ------------------------------------------------------------------ kod
def header(path):
    return f"# ===== FILE: {path} =====\n"


def code_chain(nm, rng, hops, pkg, suffix=""):
    m1, m2, m3 = nm.mod(), nm.mod(), nm.mod()
    C, f, g = nm.const(), nm.func(), nm.func()
    if suffix:
        m1, m2, m3 = m1 + suffix, m2 + suffix, m3 + suffix
        C, f, g = C + suffix.upper(), f + suffix, g + suffix
    N, k, j = rng.randint(5, 60), rng.randint(2, 5), rng.randint(3, 30)
    files = [(f"{pkg}/{m1}.py",
              f'"""Limits for the {m1.replace("_", " ")} component."""\n\n{C} = {N}\n')]
    ans, name, call, mod = N, C, False, m1
    q = f"In the package `{pkg}`, what is the value of `{C}`?"
    if hops >= 2:
        files.append((f"{pkg}/{m2}.py",
                      f"from {pkg}.{m1} import {C}\n\n\ndef {f}():\n    return {C} * {k}\n"))
        ans, name, call, mod = N * k, f, True, m2
        q = f"In the package `{pkg}`, what integer does `{f}()` return?"
    if hops >= 3:
        files.append((f"{pkg}/{m3}.py",
                      f"from {pkg}.{m2} import {f}\n\n\ndef {g}():\n    return {f}() + {j}\n"))
        ans, name, call, mod = N * k + j, g, True, m3
        q = f"In the package `{pkg}`, what integer does `{g}()` return?"
    check = f"from {pkg}.{mod} import {name}; print({name}{'()' if call else ''})"
    return dict(files=files, question=q, answer=str(ans), check=check, anchor=name)


def code_agg(nm, rng, pkg, suffix=""):
    ms = [nm.mod() for _ in range(4)]
    fs = [nm.func() for _ in range(4)]
    if suffix:
        ms = [m + suffix for m in ms]
        fs = [x + suffix for x in fs]
    ns = [rng.randint(10, 99) for _ in range(3)]
    files = [(f"{pkg}/{ms[i]}.py", f"def {fs[i]}():\n    return {ns[i]}\n") for i in range(3)]
    imports = "".join(f"from {pkg}.{ms[i]} import {fs[i]}\n" for i in range(3))
    files.append((f"{pkg}/{ms[3]}.py",
                  f"{imports}\n\ndef {fs[3]}():\n    return {fs[0]}() + {fs[1]}() + {fs[2]}()\n"))
    q = f"In the package `{pkg}`, what integer does `{fs[3]}()` return?"
    check = f"from {pkg}.{ms[3]} import {fs[3]}; print({fs[3]}())"
    return dict(files=files, question=q, answer=str(sum(ns)), check=check, anchor=fs[3])


def verify_code(pkg, all_files, check, answer):
    """Uruchamia wygenerowany kod i sprawdza, że odpowiedź się zgadza."""
    with tempfile.TemporaryDirectory() as d:
        for path, src in all_files:
            p = Path(d) / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src)
        (Path(d) / pkg / "__init__.py").write_text("")
        r = subprocess.run([sys.executable, "-c", check], cwd=d,
                           capture_output=True, text=True, timeout=30)
        if r.stdout.strip() != answer:
            raise RuntimeError(f"weryfikacja kodu nie przeszła: {r.stdout!r} {r.stderr[-300:]} != {answer}")


# --------------------------------------------------------------- korpus
def load_pieces(kind, src, exclude, ext):
    pieces = []
    files = sorted(p for p in Path(src).rglob("*") if p.is_file())
    if kind == "text":
        for p in files:
            if p.suffix != ".txt" or any(x in p.name for x in exclude):
                continue
            t = p.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
            m = re.search(r"\*\*\* ?START OF.*?\*\*\*", t)
            if m:
                t = t[m.end():]
            m = re.search(r"\*\*\* ?END OF", t)
            if m:
                t = t[:m.start()]
            paras = [x.strip() for x in re.split(r"\n\s*\n+", t) if x.strip()]
            if len(paras) < 50:  # tekst bez pustych linii: tniemy co 8 linii
                lines = t.split("\n")
                paras = ["\n".join(lines[i:i + 8]) for i in range(0, len(lines), 8)]
            pieces.extend(paras)
    else:
        skip = {"test", "tests", "__pycache__", "site-packages", ".git", "node_modules", "venv"}
        for p in files:
            rel = p.relative_to(src)
            if p.suffix != ext or skip & set(rel.parts) or any(x in str(rel) for x in exclude):
                continue
            if not (200 < p.stat().st_size < 200_000):
                continue
            try:
                t = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            pieces.append(header(rel.as_posix()) + t.rstrip() + "\n")
    return pieces


def make_counter(name, chars_per_token=4.0):
    if name == "approx":
        print(f"UWAGA: tryb approx liczy ~{chars_per_token} znaku = 1 token; "
              "do właściwych danych użyj prawdziwego tokenizera.")
        return lambda s: max(1, int(len(s) / chars_per_token))
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(name)
    return lambda s: len(tok.encode(s, add_special_tokens=False))


# ---------------------------------------------------------------- skład
def build_instance(a, pieces, corpus_lower, count, cache, T, task, i):
    rng = random.Random(f"{a.seed}-{a.name}-{T}-{task}-{i}")
    nm = Namer(rng, corpus_lower)
    code = a.kind == "code"
    pkg = nm.pkg() if code else None
    hops = int(task[5]) if task.startswith("chain") else 0

    def make(suffix="", near=None):
        if code:
            return code_chain(nm, rng, hops, pkg, suffix) if hops else code_agg(nm, rng, pkg, suffix)
        return text_chain(nm, rng, hops, near) if hops else text_agg(nm, rng)

    real = make()
    decoys = []
    for d in range(a.decoys):
        if code:
            decoys.append(make(suffix=["_legacy", "_v2", ""][d % 3]))
        else:
            near = real["anchor"].split()[0] if (hops and d == 0) else None
            decoys.append(make(near=near))

    needles = []  # (tekst, jest_prawdziwy)
    if code:
        all_files = list(real["files"]) + [f for dd in decoys for f in dd["files"]]
        verify_code(pkg, all_files, real["check"], real["answer"])
        for dd in decoys:
            verify_code(pkg, all_files, dd["check"], dd["answer"])
        needles += [(header(p) + s.rstrip() + "\n", True) for p, s in real["files"]]
        needles += [(header(p) + s.rstrip() + "\n", False) for dd in decoys for p, s in dd["files"]]
    else:
        needles += [(f, True) for f in real["facts"]]
        needles += [(f, False) for dd in decoys for f in dd["facts"]]
    rng.shuffle(needles)

    wrap = CODE_WRAP if code else TEXT_WRAP
    overhead = count(wrap.format(context="", question=real["question"]))
    needle_tokens = sum(count(n) + 1 for n, _ in needles)
    budget = T - overhead - needle_tokens

    def ptok(k):
        if k not in cache:
            cache[k] = count(pieces[k]) + 1
        return cache[k]

    n = len(pieces)
    k = rng.randrange(n)
    fill, used = [], 0
    while len(fill) < n:
        t = ptok(k)
        if used + t <= budget:
            fill.append(pieces[k])
            used += t
            k = (k + 1) % n
            continue
        rem = budget - used
        if code and rem > 300:  # ostatni plik ucinamy na granicy linii
            piece = pieces[k]
            cut = int(rem / (t / max(1, len(piece))) * 0.95)
            part = piece[:cut].rsplit("\n", 1)[0]
            fill.append(part + "\n")
        break

    slots = [[] for _ in range(len(fill) + 1)]
    for nd in needles:
        slots[rng.randint(0, len(fill))].append(nd)
    seq = []
    for idx in range(len(fill) + 1):
        seq.extend(("N", x) for x in slots[idx])
        if idx < len(fill):
            seq.append(("F", fill[idx]))

    def render(seq):
        return "\n\n".join(x if tag == "F" else x[0] for tag, x in seq)

    prompt = wrap.format(context=render(seq), question=real["question"])
    tokens = count(prompt)
    while tokens > T:  # zapas: obcinamy wypełnienie od końca
        excess, removed = tokens - T, 0
        while removed < excess + 5 and any(t == "F" for t, _ in seq):
            j = max(x for x, (t, _) in enumerate(seq) if t == "F")
            removed += count(seq[j][1]) + 1
            del seq[j]
        prompt = wrap.format(context=render(seq), question=real["question"])
        tokens = count(prompt)

    ctx = render(seq)
    pos, run = [], 0
    for tag, x in seq:
        if tag == "N" and x[1]:
            pos.append(round(run / max(1, len(ctx)), 3))
        run += len(x if tag == "F" else x[0]) + 2
    return dict(prompt=prompt, tokens=tokens, question=real["question"],
                answer=real["answer"], positions=sorted(pos), n_facts=len(pos))


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # polskie znaki w konsoli Windows
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kind", choices=["text", "code"], required=True)
    p.add_argument("--src", required=True, help="katalog z książkami (.txt) albo z repozytorium")
    p.add_argument("--name", required=True)
    p.add_argument("--out", default="datasets")
    p.add_argument("--lengths", type=int, nargs="+", required=True, help="docelowa liczba tokenów promptu")
    p.add_argument("--tasks", nargs="+", default=["chain1", "chain2", "chain3", "agg"])
    p.add_argument("--n", type=int, default=5, help="liczba pytań na zadanie i długość")
    p.add_argument("--decoys", type=int, default=3)
    p.add_argument("--tokenizer", default="Qwen/Qwen3.8-27B-FP8",
                   help="nazwa tokenizera z Hugging Face (służy tylko do LICZENIA tokenów) albo 'approx'")
    p.add_argument("--chars-per-token", type=float, default=4.0, help="tylko dla --tokenizer approx")
    p.add_argument("--ext", default=".py")
    p.add_argument("--exclude", nargs="*", default=[], help="fragmenty nazw plików do pominięcia")
    p.add_argument("--seed", type=int, default=1)
    a = p.parse_args()

    count = make_counter(a.tokenizer, a.chars_per_token)
    pieces = load_pieces(a.kind, a.src, a.exclude, a.ext)
    if not pieces:
        sys.exit("Brak plików w --src.")
    corpus_lower = "\n".join(pieces).lower()
    print(f"Wczytano {len(pieces)} fragmentów, {len(corpus_lower) / 1e6:.1f} mln znaków.")

    out = Path(a.out) / a.name
    out.mkdir(parents=True, exist_ok=True)
    cache = {}
    with open(out / "meta.jsonl", "w", encoding="utf-8") as meta:
        for T in a.lengths:
            d = out / f"{T // 1000}k"
            d.mkdir(exist_ok=True)
            for task in a.tasks:
                for i in range(a.n):
                    r = build_instance(a, pieces, corpus_lower, count, cache, T, task, i)
                    iid = f"{a.name}_{T // 1000}k_{task}_{i:02d}"
                    (d / f"{iid}.txt").write_text(r.pop("prompt"), encoding="utf-8")
                    meta.write(json.dumps(dict(id=iid, dataset=a.name, task=task,
                                               target_tokens=T, **r), ensure_ascii=False) + "\n")
                    meta.flush()
                    print(iid, r["tokens"], "tok | odp:", r["answer"], "| pozycje:", r["positions"])


if __name__ == "__main__":
    main()
