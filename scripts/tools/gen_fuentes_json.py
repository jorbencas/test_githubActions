"""gen_fuentes_json.py — Regenera el snapshot del gestor de fuentes.

Fuente de verdad: ``FUENTES`` en ``utils/constants_sources.py`` (lo que usan los
scrapers). Escribe ``public/data/fuentes.json`` con las mismas entradas, conservando
además las que solo existan en la web (p. ej. las fuentes cine con ``"proyecto"``).

Uso:
    python -m scripts.tools.gen_fuentes_json

Lo ejecuta el workflow ``fuentes_snapshot.yml`` tras cada push que toque
``scripts/utils/constants_sources.py``, para que la web (surge.sh) se actualice sola.
"""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from utils.constants_sources import FUENTES  # noqa: E402

SNAPSHOT = REPO_DIR / 'public' / 'data' / 'fuentes.json'


def construir():
    """Devuelve el dict resultado: FUENTES + entradas propias de la web."""
    existentes = {}
    if SNAPSHOT.exists():
        existentes = json.loads(SNAPSHOT.read_text(encoding='utf-8'))

    resultado = {nombre: dict(info) for nombre, info in FUENTES.items()}
    conservadas = []
    for nombre, info in existentes.items():
        if nombre not in resultado:
            resultado[nombre] = info
            conservadas.append(nombre)
    return resultado, existentes, conservadas


def main() -> None:
    resultado, existentes, conservadas = construir()

    if existentes and existentes == resultado:
        print(f"✅ fuentes.json ya está sincronizado ({len(resultado)} fuentes)")
        return

    texto = json.dumps(resultado, indent=2, ensure_ascii=False) + '\n'
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(texto, encoding='utf-8', newline='\n')

    antes = len(existentes)
    print(f"📦 fuentes.json regenerado: {antes} → {len(resultado)} fuentes")
    if conservadas:
        print(f"   Conservadas {len(conservadas)} entradas solo-web: {', '.join(conservadas)}")


if __name__ == '__main__':
    main()
