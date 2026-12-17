# Przykłady zadań
 
Przykłady pochodzą z wygenerowanych datasetów (`text_A`, `code_A`). `[...]` oznacza długi szum: fragmenty powieści albo pliki prawdziwego repozytorium. W kontekście fakty leżą w losowej kolejności i miejscach, tu dla czytelności w kolejności łańcucha. Wśród szumu są też wabiki (domyślnie 3 zespoły podobnych faktów), pokazane w sekcji [Wabiki](#wabiki).
 
Zadania: [chain1](#chain1) · [chain2](#chain2) · [chain3](#chain3) · [agg](#agg) · [wabiki](#wabiki)
 
## chain1
 
**Jeden fakt.** Kontrola: odpowiedź jest w jednym fakcie, trzeba go tylko znaleźć wśród szumu i wabików.
 
**Tekst**
 
> [...] Nikor Quilbren learned the craft from Dorpen Marzel. [...]
> Pytanie: Who was trained by Dorpen Marzel? → `Nikor Quilbren`
 
**Kod**
 
```python
[...]
# ===== FILE: quilillib/juniper_quarry.py =====
"""Limits for the juniper quarry component."""
 
MAX_RUSTIC_EMBER = 12
[...]
```
 
> Pytanie: In the package `quilillib`, what is the value of `MAX_RUSTIC_EMBER`? → `12`
 
## chain2
 
**Dwa fakty w łańcuchu.** Odpowiedź wynika dopiero z połączenia dwóch faktów: pierwszy wskazuje, o kogo (co) chodzi, drugi daje szukaną wartość.
 
**Tekst**
 
> [...] According to local accounts, Lumbren Haldru learned the craft from Quiltas Zellum. [...] Lumbren Haldru later settled in Quilvastad. [...]
> Pytanie: In which town did the person trained by Quiltas Zellum eventually settle? → `Quilvastad`
 
**Kod**
 
```python
[...]
# ===== FILE: yladorlib/garnet_anchor.py =====
"""Limits for the garnet anchor component."""
 
MAX_HOLLOW_ZEPHYR = 18
[...]
# ===== FILE: yladorlib/ember_meadow.py =====
from yladorlib.garnet_anchor import MAX_HOLLOW_ZEPHYR
 
 
def gather_harbor_signal():
    return MAX_HOLLOW_ZEPHYR * 4
[...]
```
 
> Pytanie: In the package `yladorlib`, what integer does `gather_harbor_signal()` return? → `72`
 
## chain3
 
**Trzy fakty w łańcuchu.** Jak wyżej, ale łańcuch ma trzy ogniwa; żaden pojedynczy fakt nie zawiera odpowiedzi.
 
**Tekst**
 
> [...] Quilvor Ilren trained Fenpen Orbren. [...] It is recorded that Fenpen Orbren later settled in Lumfenhollow. [...] Old letters mention that the province of Drumelmark includes the town of Lumfenhollow. [...]
> Pytanie: In which province does the person trained by Quilvor Ilren live? → `Drumelmark`
 
**Kod**
 
```python
[...]
# ===== FILE: calniklib/zephyr_signal.py =====
"""Limits for the zephyr signal component."""
 
MAX_UMBER_ISLAND = 46
[...]
# ===== FILE: calniklib/beacon_ledger.py =====
from calniklib.zephyr_signal import MAX_UMBER_ISLAND
 
 
def resolve_ledger_lantern():
    return MAX_UMBER_ISLAND * 5
[...]
# ===== FILE: calniklib/relay_ember.py =====
from calniklib.beacon_ledger import resolve_ledger_lantern
 
 
def assess_juniper_kiln():
    return resolve_ledger_lantern() + 3
[...]
```
 
> Pytanie: In the package `calniklib`, what integer does `assess_juniper_kiln()` return? → `233`
 
## agg
 
**Agregacja.** Jeden fakt podaje listę elementów, trzy kolejne wartości poszczególnych elementów; trzeba je znaleźć i zsumować.
 
**Tekst**
 
> [...] It is recorded that the Guild of Drukra runs three depots: Tortas, Calil and Torvor. [...] 63 crates were delivered to the Tortas depot that spring. [...] 390 crates were delivered to the Calil depot that spring. [...] The Torvor depot received 112 crates in the spring shipment. [...]
> Pytanie: How many crates in total did the depots of the Guild of Drukra receive in the spring shipment? → `565`
 
**Kod**
 
```python
[...]
# ===== FILE: halmellib/ember_juniper.py =====
def collect_tundra_garnet():
    return 92
[...]
# ===== FILE: halmellib/juniper_willow.py =====
def resolve_signal_juniper():
    return 67
[...]
# ===== FILE: halmellib/delta_yarrow.py =====
def compute_delta_zephyr():
    return 56
[...]
# ===== FILE: halmellib/anchor_beacon.py =====
from halmellib.ember_juniper import collect_tundra_garnet
from halmellib.juniper_willow import resolve_signal_juniper
from halmellib.delta_yarrow import compute_delta_zephyr
 
 
def derive_pebble_lantern():
    return collect_tundra_garnet() + resolve_signal_juniper() + compute_delta_zephyr()
[...]
```
 
> Pytanie: In the package `halmellib`, what integer does `derive_pebble_lantern()` return? → `215`
 
## Wabiki
 
Do każdego pytania generator dokłada zespoły wabików (`--decoys`, domyślnie 3): fakty o tej samej budowie co właściwe, ale z innymi bohaterami lub nazwami i innymi wartościami. Każdy wabik prowadzi do innej, błędnej odpowiedzi, więc model musi śledzić właściwy łańcuch, a nie tylko wybrać pierwszy pasujący. Poniżej wabiki do pytań z sekcji [chain3](#chain3).
 
**Tekst**
 
> Pytanie: In which province does the person trained by Quilvor Ilren live? → `Drumelmark`
 
Wabik 1: to samo imię, inne nazwisko (pierwsze ogniwo łatwo pomylić):
 
> [...] According to local accounts, Lumtas Krator learned the craft from Quilvor Kraost. [...] It is recorded that Lumtas Krator later settled in Marpenhollow. [...] Marpenhollow lies in the province of Torhalmark. [...]
> Ten łańcuch prowadzi do `Torhalmark`.
 
Wabik 2: zupełnie inni bohaterowie:
 
> [...] Orost Zelor learned the craft from Brenhal Lumfen. [...] Orost Zelor later settled in Voroststad. [...] It is recorded that the province of Fentasmark includes the town of Voroststad. [...]
> Ten łańcuch prowadzi do `Fentasmark`.
 
**Kod**
 
> Pytanie: In the package `calniklib`, what integer does `assess_juniper_kiln()` return? → `233`
 
Wabik 1: te same typy plików, importy i obliczenia, inne nazwy i wartości (nazwy z końcówką `_legacy`; kolejne wabiki mają `_v2` lub bez końcówki):
 
```python
[...]
# ===== FILE: calniklib/signal_yarrow_legacy.py =====
"""Limits for the signal yarrow legacy component."""
 
MAX_CALM_TUNDRA_LEGACY = 58
[...]
# ===== FILE: calniklib/yarrow_lantern_legacy.py =====
from calniklib.signal_yarrow_legacy import MAX_CALM_TUNDRA_LEGACY
 
 
def collect_zephyr_zephyr_legacy():
    return MAX_CALM_TUNDRA_LEGACY * 3
[...]
# ===== FILE: calniklib/willow_juniper_legacy.py =====
from calniklib.yarrow_lantern_legacy import collect_zephyr_zephyr_legacy
 
 
def estimate_lantern_willow_legacy():
    return collect_zephyr_zephyr_legacy() + 14
[...]
```
 
> `estimate_lantern_willow_legacy()` zwróciłoby `188`, a nie `233`.
 
