# Gdzie model gubi informacje? Długi kontekst w LLM
 
Projekt sprawdza, czy model potrafi **powiązać kilka faktów rozrzuconych w długim kontekście** (tekst książek albo kod źródłowy), gdy wokół jest dużo szumu.
 
## Jak to działa
 
1. **Generator** (`scripts/build_dataset.py`) bierze prawdziwy szum (książki lub kod ze `sources/`), wstawia w losowe miejsca fikcyjne fakty („igły”) i zapisuje **gotowe prompty**: instrukcja + kontekst + pytanie. Poprawne odpowiedzi trafiają do `meta.jsonl`. Generator nie używa żadnego modelu językowego.
2. **Skrypt testowy** (`scripts/run_eval.py`) wysyła prompty do modelu, porównuje odpowiedzi z `meta.jsonl` i zapisuje wyniki w `results/`.
 
Jeden prompt to jedno pytanie z jednego zadania (tabela niżej). Dataset zawiera prompty dla wszystkich zadań, a wybór ustawia się parametrem `--tasks`.
 
## Struktura
 
```
docs/examples.md   przykłady zadań (tekst i kod)
scripts/           build_dataset.py (generator), run_eval.py (testy modeli)
sources/           text_A, text_B (książki, w repo); code_A, code_B (repozytoria, do sklonowania)
datasets/<nazwa>/  generowane lokalnie: prompty <120k|900k>/*.txt (nie w gicie) + meta.jsonl (w gicie)
results/           wyniki testów (jsonl)
make_datasets.ps1  komendy generujące wszystkie 4 datasety
```
 
## Szybki start po sklonowaniu
 
```powershell
pip install -r requirements.txt
copy .env.example .env      # wpisz klucz w SLURM5G_API_KEY
 
# repozytoria z kodem (potrzebne tylko do datasetów code_A i code_B)
git clone --depth 1 --branch v3.12.0 https://github.com/python/cpython sources/code_A
git clone --depth 1 --branch 5.2 https://github.com/django/django sources/code_B
 
.\make_datasets.ps1         # generuje text_A, text_B, code_A, code_B
```
 
Datasety tekstowe nie wymagają klonowania, więc wystarczą pierwsze dwie komendy ze skryptu. Modele instytutu (`large-reasoning`, `strata-big`) działają tylko przez [VPN Instytutu](https://vpn.tele.agh.edu.pl).
 
## Użycie
 
**Generowanie** (parametry: `--lengths` długości w tokenach, `--tasks` zadania, `--n` liczba pytań na zadanie, `--decoys` liczba wabików, `--seed`):
 
```powershell
python scripts\build_dataset.py --kind text --src sources\text_A --exclude bible --name text_A `
  --lengths 120000 --tasks chain2 chain3 --n 3 --tokenizer Qwen/Qwen3.8-27B-FP8
```
 
Efekt: `datasets/text_A/120k/*.txt` (prompty) i `datasets/text_A/meta.jsonl` (pytanie, odpowiedź, pozycje igieł, liczba tokenów). Tokenizer z Hugging Face służy tylko do liczenia tokenów (`--tokenizer approx` do szybkiego testu).
 
**Test modelu:**
 
```powershell
python scripts\run_eval.py --dataset datasets\text_A --model large-reasoning --lengths 120000 --limit 1   # próba
python scripts\run_eval.py --dataset datasets\text_A --model large-reasoning --lengths 120000            # całość
```
 
Na końcu wypisuje się tabela trafności; przerwany przebieg wznowisz tą samą komendą. **Modele online (900k)** testujemy ręcznie: wklej `datasets/<nazwa>/900k/<id>.txt` do czatu i porównaj odpowiedź z polem `answer` w `meta.jsonl`.
 
**Datasety są jednorazowe.** Prompty ważą ok. 300 MB, więc nie ma ich w repozytorium. Generator jest deterministyczny: te same źródła (wersje jak wyżej), `--seed` i tokenizer dają te same prompty. W gicie zostaje `meta.jsonl`, do którego odnoszą się wyniki.
 
## Co jest w kontekście
 
| Zadanie | Liczba faktów | Co trzeba zrobić | Przykład (tekst i kod) |
|---|---|---|---|
| `chain1` | 1 | samo wyszukanie (kontrola) | [zobacz](docs/examples.md#chain1) |
| `chain2` | 2 | połączyć fakty w łańcuch | [zobacz](docs/examples.md#chain2) |
| `chain3` | 3 | połączyć łańcuch trzech faktów | [zobacz](docs/examples.md#chain3) |
| `agg` | 4 | znaleźć listę elementów i zsumować ich wartości | [zobacz](docs/examples.md#agg) |
 
W prompcie są igły tylko jednego zadania, każdego w **4 zespołach**: jeden prawdziwy (z niego wynika odpowiedź) i 3 wabiki o tej samej budowie. Razem to 4 (`chain1`), 8 (`chain2`), 12 (`chain3`) albo 16 (`agg`) igieł, z czego do odpowiedzi potrzeba 1, 2, 3 lub 4. Fakty leżą wymieszane w losowych miejscach i kolejności. Są fikcyjne (zmyślone nazwy), więc odpowiedzi nie da się znać z pamięci.
 
Przy domyślnym `--n 5` jest 20 promptów na dataset i długość (4 zadania × 5), czyli 40 na dataset przy dwóch długościach (120k i 900k).
 
### Dlaczego to nie jest samo wyszukiwanie
 
- Poza kontrolnym `chain1` żaden pojedynczy fakt nie zawiera odpowiedzi: trzeba przejść cały łańcuch (osoba → uczeń → miasto → prowincja albo stała → funkcja → funkcja).
- Pytanie nie powtarza słów z ostatniego faktu, więc samo dopasowanie tekstu nie wystarczy.
- Fakty bywają zapisane „od końca” („B learned the craft from A”), więc model musi odwrócić relację.
- W kodzie trzeba wykonać obliczenia po drodze, a w `agg` zsumować trzy wartości.
- [Wabiki](docs/examples.md#wabiki) mają taką samą budowę jak igły (w tekście pierwszy wabik ma to samo imię z innym nazwiskiem), więc utrudniają odróżnienie właściwego łańcucha od podobnych.
 
