# Generuje 4 datasety (uruchom z katalogu projektu: .\make_datasets.ps1)
# Długości: 120000 dla modeli lokalnych (zostaje miejsce na 8192 tokenów odpowiedzi
# w limicie 131072), 900000 dla modeli online (limit ~1M).
$T = "Qwen/Qwen3.8-27B-FP8"
$L = "120000", "900000"
python scripts\build_dataset.py --kind text --src sources\text_A --exclude bible --name text_A --lengths $L --n 5 --tokenizer $T
python scripts\build_dataset.py --kind text --src sources\text_B --name text_B --lengths $L --n 5 --tokenizer $T
python scripts\build_dataset.py --kind code --src sources\code_A\Lib --name code_A --lengths $L --n 5 --tokenizer $T
python scripts\build_dataset.py --kind code --src sources\code_B\django --name code_B --lengths $L --n 5 --tokenizer $T
