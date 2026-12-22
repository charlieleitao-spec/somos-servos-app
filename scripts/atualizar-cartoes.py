"""Atualiza o calendário Android e a galeria a partir do santoral do Liturgia OSM."""
import argparse
import html
import importlib.util
import json
from pathlib import Path
import tempfile
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
# Liturgia OSM 4.9.143 (v4.9.143).
SOURCE_URL = (
    "https://raw.githubusercontent.com/charlieleitao-spec/liturgia-osm/"
    "fe2508dd73b95ce8ba49a441509b52cdb8d61f0a/www/data/santoral.json"
)
GRADES = {
    "comemoracao": "Comemoração",
    "memoria": "Memória",
    "memoria_facultativa": "Memória facultativa",
    "festa": "Festa",
    "solenidade": "Solenidade",
}


def write_calendar(data):
    entries = [
        [item["month"], item["day"], item["title"], GRADES[item["grau"]]]
        for item in data
    ]
    if len({(month, day) for month, day, *_ in entries}) != len(entries):
        raise ValueError("Data duplicada no santoral")
    path = ROOT / "android-src/web/android-calendar.json"
    path.write_text(json.dumps(sorted(entries), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_cards(data):
    from PIL import Image

    spec = importlib.util.spec_from_file_location("cartao", ROOT / "gerar-cartao.py")
    cartao = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cartao)
    output = ROOT / "cartoes"
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "santoral.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        cartao.main([
            "--todos", "--dir", folder, "--out", str(output),
            "--emblema", str(ROOT / "assets/emblema-osm-oficial.png"),
        ])

    cards = []
    for item in data:
        month, day = item["month"], item["day"]
        key = f"{month:02d}-{day:02d}"
        title = item["title"]
        grade = GRADES[item["grau"]]
        date = f"{day} de {cartao.MESES[month-1]}"
        caption = (
            f"{title} · {grade} · {date}\n\n"
            "Conheça esta memória da família servita e reze conosco.\n\n"
            "Somos Servos: https://somosservos.blogspot.com/\n"
            "Hoje na Família Servita: https://charlieleitao-spec.github.io/hoje-familia-servita/\n"
        )
        (output / f"cartao-{key}.txt").write_text(caption, encoding="utf-8")
        safe = html.escape(title)
        cards.append(
            f'<article><h2>{safe}</h2><p>{day:02d}/{month:02d}</p>'
            f'<img src="cartao-{key}.png?v=2" alt="Cartão de {safe}" loading="lazy" width="1080" height="1350">'
            f'<p><a href="cartao-{key}.png" download>Baixar imagem</a> · '
            f'<a href="cartao-{key}.txt" download>Baixar legenda</a></p></article>'
        )
    page='<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Cartões do Santoral Servita</title><style>:root{font-family:Georgia,serif;color:#173b67;background:#faf7f0}body{max-width:850px;margin:auto;padding:24px;line-height:1.6}article{background:white;border:1px solid #ddd5c6;border-radius:12px;padding:20px;margin:20px 0}img{max-width:100%;height:auto}a{display:inline-block;min-height:44px;color:#173b67}h1{font-size:1.8rem}</style><header><h1>Cartões do Santoral Servita</h1><p>Trechos curtos, emblema oficial e links nas legendas. As legendas desta coleção levam ao blog e ao aplicativo; as dos posts diários levam à postagem correspondente.</p><a href="../index.html">Voltar ao Somos Servos</a> · <a href="../recursos.html">Recursos da família servita</a></header><main>'+''.join(cards)+'</main></html>'
    (output / "index.html").write_text(page,encoding='utf-8')

    for item in data:
        with Image.open(output / f"cartao-{item['month']:02d}-{item['day']:02d}.png") as image:
            if image.size != (1080, 1350):
                raise ValueError(f"Dimensões inválidas: {image.filename}")
    print(f"{len(data)} cartões e legendas atualizados e dimensões verificadas.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calendar-only", action="store_true", help="Gera somente o calendário Android")
    parser.add_argument("--santoral", type=Path, help="Usa uma cópia local do santoral da versão indicada")
    args = parser.parse_args()
    if args.santoral:
        data = json.loads(args.santoral.read_text(encoding="utf-8"))
    else:
        with urllib.request.urlopen(SOURCE_URL, timeout=60) as response:
            data = json.load(response)
    write_calendar(data)
    if not args.calendar_only:
        write_cards(data)
