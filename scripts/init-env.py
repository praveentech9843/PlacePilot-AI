from pathlib import Path
from secrets import token_hex

root = Path(__file__).resolve().parents[1]
template = (root / ".env.example").read_text(encoding="utf-8")
with (root / ".env").open("x", encoding="utf-8") as output:
    for line in template.splitlines():
        if line.endswith("_PASSWORD="):
            line += token_hex(32)
        print(line, file=output)
