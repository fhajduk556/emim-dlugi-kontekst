# Przykłady zadań
 
Przykłady pochodzą z wygenerowanych datasetów (`text_A`, `code_A`). `[...]` oznacza długi szum: fragmenty powieści albo pliki prawdziwego repozytorium. W kontekście fakty leżą w losowej kolejności i miejscach, tu dla czytelności w kolejności łańcucha. Wśród szumu są też wabiki (3 zespoły podobnych faktów), których tu nie pokazano.
 
Zadania: [chain1](#chain1) · [chain2](#chain2) · [chain3](#chain3) · [agg](#agg)
 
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
Pytanie: In the package `quilillib`, what is the value of `MAX_RUSTIC_EMBER`? → 12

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
Pytanie: In the package `yladorlib`, what integer does `gather_harbor_signal()` return? → 72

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
Pytanie: In the package `calniklib`, what integer does `assess_juniper_kiln()` return? → 233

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
Pytanie: In the package `halmellib`, what integer does `derive_pebble_lantern()` return? → 215