#!/usr/bin/env python3
"""Gera artes de Instagram no padrão do @geekemorbita a partir das notícias do radar.

Lê noticias/news.json (o mesmo arquivo que o radar publica), baixa a foto de cada
notícia mais recente e monta a arte 1080x1350: faixa branca com o logo, o nome, o selo
de verificado, o @ e o título em caixa alta; a foto embaixo; nosso logo no canto.
Também escreve um rascunho de legenda para cada arte.

Não mexe no radar nem nos arquivos da pasta noticias/. Só escreve na pasta de saída.

Uso:
    python3 instagram-artes/gerar_artes.py --news noticias/news.json --saida artes --quantidade 12
"""
from __future__ import annotations

import argparse
import html
import io
import json
import math
import os
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
LOGO = AQUI / "logo.webp"
W, H = 1080, 1350
NOME = "Geek em Órbita"
ARROBA = "@geekemorbita"
MAX_HASHTAGS = 5
MAX_BYTES_FOTO = 15 * 1024 * 1024
# Mesmo agente que o radar usa para ler as fontes (radar-geek/radar_geek.py).
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

HASHTAGS_CATEGORIA = {
    "games": ["#games", "#gamer"],
    "cinema": ["#cinema", "#filmes"],
    "animacao": ["#anime", "#animacao"],
    "colecionaveis": ["#colecionaveis", "#actionfigures"],
    "geek": ["#geek", "#culturapop"],
}
PERGUNTA_CATEGORIA = {
    "games": "Você vai jogar?",
    "cinema": "Vai ver no cinema?",
    "animacao": "Você acompanha?",
    "colecionaveis": "Você compraria?",
    "geek": "O que você achou?",
}
PERGUNTA_TAG = {
    "luto": "Qual trabalho dele marcou você?",
    "escalacao": "Gostou da escolha?",
    "analise": "Concorda?",
    "evento": "Você vai?",
}
# Palavras que não devem ficar no fim de uma linha do título nem sozinhas na última.
CURTAS = {"O", "A", "OS", "AS", "E", "É", "DE", "DO", "DA", "DOS", "DAS", "EM", "NO", "NA", "NOS", "NAS",
          "UM", "UMA", "À", "AO", "COM", "POR", "PARA", "SE", "QUE"}


# ---------------------------------------------------------------- escolha e textos

def escolher(artigos: list[dict], quantidade: int) -> list[dict]:
    """As notícias mais recentes que têm foto, sem repetir id nem título."""
    vistos_id, vistos_titulo, saida = set(), set(), []
    ordem = sorted(artigos, key=lambda a: str(a.get("publishedAt") or ""), reverse=True)
    for a in ordem:
        titulo = str(a.get("title") or "").strip()
        foto = str(a.get("image") or "").strip()
        chave = titulo.casefold()
        if not titulo or not foto.startswith("http") or a.get("id") in vistos_id or chave in vistos_titulo:
            continue
        vistos_id.add(a.get("id"))
        vistos_titulo.add(chave)
        saida.append(a)
        if len(saida) >= quantidade:
            break
    return saida


def slug(texto: str, palavras: int = 6) -> str:
    base = unicodedata.normalize("NFD", texto)
    base = "".join(ch for ch in base if unicodedata.category(ch) != "Mn").lower()
    partes = re.sub(r"[^a-z0-9]+", " ", base).split()
    return "-".join(partes[:palavras])[:48] or "noticia"


def _tags(artigo: dict) -> list[str]:
    tags = artigo.get("tags") or []
    return [str(t) for t in tags] if isinstance(tags, list) else []


def hashtags(artigo: dict) -> list[str]:
    lista = list(HASHTAGS_CATEGORIA.get(str(artigo.get("category") or ""), ["#geek"]))
    if "luto" in _tags(artigo):
        lista = ["#homenagem"] + lista
    lista = [t for t in lista if t != "#geekemorbita"][: MAX_HASHTAGS - 1]
    return lista + ["#geekemorbita"]


def _resumo(texto: str, limite: int = 320) -> str:
    texto = re.sub(r"\s+", " ", str(texto or "")).strip()
    if len(texto) <= limite:
        return texto
    corte = texto[:limite]
    fim = max(corte.rfind(". "), corte.rfind("! "), corte.rfind("? "))
    return corte[: fim + 1] if fim > 80 else corte.rsplit(" ", 1)[0] + "…"


def legenda(artigo: dict) -> str:
    """Rascunho de legenda em estrofes: gancho, o que aconteceu, pergunta, créditos e hashtags.

    É um ponto de partida para revisar (ou mandar para a IA do Estúdio melhorar):
    o robô não escreve curiosidade nem a voz da página, porque não pode inventar fatos.
    """
    titulo = str(artigo.get("title") or "").strip()
    resumo = _resumo(artigo.get("excerpt") or "")
    fonte = str(artigo.get("sourceName") or "").strip() or "Reprodução"
    tags = _tags(artigo)
    pergunta = next((PERGUNTA_TAG[t] for t in tags if t in PERGUNTA_TAG), None) \
        or PERGUNTA_CATEGORIA.get(str(artigo.get("category") or ""), "O que você achou?")
    if "luto" in tags:
        pergunta = PERGUNTA_TAG["luto"]
    blocos = [titulo]
    if resumo and resumo.casefold() != titulo.casefold():
        blocos.append(resumo)
    blocos.append(pergunta)
    blocos.append(f"Fonte: {fonte}\nImagem: Reprodução/{fonte}")
    blocos.append(" ".join(hashtags(artigo)))
    return "\n\n".join(blocos)


def quebrar(texto: str, largura: float, medir) -> list[str]:
    """Quebra o texto em linhas que cabem na largura (medir(texto) -> pixels)."""
    linhas, atual = [], ""
    for palavra in texto.split():
        teste = f"{atual} {palavra}".strip()
        if not atual or medir(teste) <= largura:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


def _penalidade(linhas: list[str]) -> int:
    p = 3 if len(linhas) > 1 and len(linhas[-1].split()) == 1 else 0
    for linha in linhas[:-1]:
        if linha.split()[-1].upper() in CURTAS:
            p += 2
    return p


def quebrar_bonito(texto: str, largura: float, medir) -> list[str]:
    """Como quebrar(), mas evita palavra sozinha na última linha e linha terminando em "DE", "O"..."""
    base = quebrar(texto, largura, medir)
    melhor, pior = base, _penalidade(base)
    fator = 0.97
    while pior and fator >= 0.66:
        tentativa = quebrar(texto, largura * fator, medir)
        if len(tentativa) == len(base):
            p = _penalidade(tentativa)
            if p < pior:
                melhor, pior = tentativa, p
        fator -= 0.03
    return melhor


# ---------------------------------------------------------------- desenho

def _fonte_arquivo(peso: str) -> Path:
    pastas = [AQUI / "fontes", Path("/usr/share/fonts/opentype/inter"), Path("/usr/share/fonts/truetype/inter")]
    for pasta in pastas:
        for ext in (".otf", ".ttf"):
            caminho = pasta / f"Inter-{peso}{ext}"
            if caminho.exists():
                return caminho
    achados = sorted(Path("/usr/share/fonts").rglob(f"Inter-{peso}.*")) if Path("/usr/share/fonts").exists() else []
    if achados:
        return achados[0]
    raise FileNotFoundError(f"Fonte Inter-{peso} não encontrada. No Ubuntu: sudo apt-get install fonts-inter")


_cache_fontes: dict = {}


def fonte(peso: str, tamanho: int):
    from PIL import ImageFont
    chave = (peso, tamanho)
    if chave not in _cache_fontes:
        _cache_fontes[chave] = ImageFont.truetype(str(_fonte_arquivo(peso)), tamanho)
    return _cache_fontes[chave]


def layout_titulo(titulo: str, altura_post: int = H):
    """Escolhe o maior tamanho de letra (até 56) que deixa a faixa branca com no máximo 40% do post."""
    pad, av = 48, 116
    topo_texto = pad + av + 24
    largura = W - pad * 2
    texto = titulo.upper().strip()
    for tamanho in range(56, 26, -2):
        f = fonte("Bold", tamanho)
        linhas = quebrar_bonito(texto, largura, f.getlength) if texto else []
        entre = round(tamanho * 1.22)
        alt_texto = (len(linhas) - 1) * entre + tamanho * 1.14 if linhas else 0
        faixa = round(topo_texto + alt_texto + 36) if linhas else pad * 2 + av
        if faixa <= altura_post * 0.40 or tamanho <= 28:
            return {"tamanho": tamanho, "linhas": linhas, "entre": entre, "faixa": faixa, "topo": topo_texto}
    raise AssertionError("inalcançável")


def _selo(tamanho: int):
    """Selo azul de verificado (oito ondas e o check branco), desenhado em 4x e reduzido."""
    from PIL import Image, ImageDraw
    k = 4
    s = tamanho * k
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, r = s / 2, s / 2 * 0.9
    pontos = []
    for i in range(160):
        t = i / 160 * 2 * math.pi
        rr = r * (1 + 0.09 * math.cos(8 * t)) / 1.09
        pontos.append((c + rr * math.cos(t), c + rr * math.sin(t)))
    d.polygon(pontos, fill=(0, 149, 246, 255))
    rr = r / 1.09
    d.line([(c - rr * .42, c + rr * .02), (c - rr * .12, c + rr * .32), (c + rr * .44, c - rr * .3)],
           fill=(255, 255, 255, 255), width=int(rr * .2), joint="curve")
    return im.resize((tamanho, tamanho), Image.LANCZOS)


def _logo_redondo(diametro: int, opacidade: float = 1.0):
    from PIL import Image, ImageChops, ImageDraw
    logo = Image.open(LOGO).convert("RGBA").resize((diametro, diametro), Image.LANCZOS)
    mascara = Image.new("L", (diametro * 4, diametro * 4), 0)
    ImageDraw.Draw(mascara).ellipse((0, 0, diametro * 4 - 1, diametro * 4 - 1), fill=255)
    mascara = mascara.resize((diametro, diametro), Image.LANCZOS)
    alfa = logo.getchannel("A").point(lambda v: int(v * opacidade))
    logo.putalpha(ImageChops.multiply(alfa, mascara))
    return logo


def arte(titulo: str, foto) -> "Image.Image":
    """Monta a arte 1080x1350 no padrão da página. `foto` é uma PIL.Image."""
    from PIL import Image, ImageDraw
    L = layout_titulo(titulo)
    post = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(post)
    pad, av = 48, 116
    # avatar com fundo branco
    post.paste(_logo_redondo(av), (pad, pad), _logo_redondo(av))
    nome_x = pad + av + 28
    f_nome = fonte("Bold", 44)
    d.text((nome_x, pad + 50), NOME, font=f_nome, fill=(15, 20, 25), anchor="ls")
    selo = _selo(38)
    post.paste(selo, (int(nome_x + f_nome.getlength(NOME) + 14), int(pad + 50 - 44 * .36 - 19)), selo)
    d.text((nome_x, pad + 97), ARROBA, font=fonte("Regular", 35), fill=(83, 100, 113), anchor="ls")
    f_tit = fonte("Bold", L["tamanho"])
    for i, linha in enumerate(L["linhas"]):
        d.text((pad, L["topo"] + L["tamanho"] * .9 + i * L["entre"]), linha, font=f_tit, fill=(15, 20, 25), anchor="ls")
    # foto: preenche a área de baixo, com o corte puxado para cima (cabeças costumam ficar no alto)
    area_y, area_h = L["faixa"], H - L["faixa"]
    foto = foto.convert("RGB")
    escala = max(W / foto.width, area_h / foto.height)
    nova = foto.resize((max(1, round(foto.width * escala)), max(1, round(foto.height * escala))), Image.LANCZOS)
    x0 = round((nova.width - W) * 0.5)
    y0 = round((nova.height - area_h) * 0.3)
    post.paste(nova.crop((x0, y0, x0 + W, y0 + area_h)), (0, area_y))
    # nossa marca no canto, semitransparente
    marca = _logo_redondo(100, 0.35)
    post.paste(marca, (W - 24 - 100, H - 24 - 100), marca)
    return post


# ---------------------------------------------------------------- rede e arquivos

def baixar_foto(url: str, timeout: int = 20):
    from PIL import Image
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "image/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        dados = resp.read(MAX_BYTES_FOTO + 1)
    if len(dados) > MAX_BYTES_FOTO:
        raise ValueError("foto grande demais")
    foto = Image.open(io.BytesIO(dados))
    foto.load()
    if min(foto.size) < 200:
        raise ValueError(f"foto pequena demais ({foto.width}x{foto.height})")
    return foto


def notas_da_release(itens: list[dict], atualizado: str, repo: str = "") -> str:
    """Texto da página da release: cada notícia com a prévia da arte, a fonte e a legenda para copiar.

    Com `repo` ("dono/repositorio"), cada arte aparece em miniatura; tocar nela baixa a arte.
    """
    base = f"https://github.com/{repo}/releases/download/artes/" if repo else ""
    linhas = [
        "# Artes para o Instagram",
        "",
        f"Notícias do radar de {atualizado}. Artes e legendas geradas automaticamente: confira antes de postar.",
        "",
        ("Toque na arte para baixar. " if base else "Para baixar uma arte, toque no nome do arquivo na lista **Assets**, no fim da página. ")
        + "A legenda de cada uma está no bloco embaixo dela, com o botão de copiar.",
    ]
    for item in itens:
        linhas += ["", f"## {item['numero']:02d}. {item['titulo']}", ""]
        if base:
            url = base + item["arquivo"]
            alt = html.escape(item["titulo"], quote=True)
            linhas += [f'<a href="{url}"><img src="{url}" width="360" alt="{alt}"></a>', ""]
        linhas += [
            f"Arte: `{item['arquivo']}` · Fonte: [{item['fonte']}]({item['url']})",
            "",
            "```text",
            item["legenda"].replace("```", "'''"),
            "```",
        ]
    return "\n".join(linhas) + "\n"


def gerar(news: Path, saida: Path, quantidade: int, baixar=baixar_foto, repo: str = "") -> list[dict]:
    dados = json.loads(news.read_text(encoding="utf-8"))
    artigos = dados.get("articles") or []
    saida.mkdir(parents=True, exist_ok=True)
    feitos = []
    for artigo in escolher(artigos, quantidade * 2):
        if len(feitos) >= quantidade:
            break
        titulo = str(artigo["title"]).strip()
        try:
            foto = baixar(str(artigo["image"]))
        except Exception as erro:  # foto fora do ar, bloqueada ou inválida: pula a notícia
            print(f"pulei: {titulo[:60]} ({type(erro).__name__}: {erro})", file=sys.stderr)
            continue
        numero = len(feitos) + 1
        arquivo = f"{numero:02d}-{slug(titulo)}.jpg"
        arte(titulo, foto).save(saida / arquivo, quality=92, optimize=True)
        feitos.append({
            "numero": numero, "arquivo": arquivo, "titulo": titulo,
            "fonte": str(artigo.get("sourceName") or "Fonte"), "url": str(artigo.get("sourceUrl") or ""),
            "legenda": legenda(artigo),
        })
        print(f"ok: {arquivo}")
    atualizado = str(dados.get("updatedAt") or "")
    (saida / "legendas.txt").write_text(
        "\n\n----------\n\n".join(f"{i['arquivo']}\n\n{i['legenda']}" for i in feitos) + "\n", encoding="utf-8")
    (saida / "LEIA.md").write_text(notas_da_release(feitos, atualizado, repo), encoding="utf-8")
    (saida / "versao.txt").write_text(atualizado + "\n", encoding="utf-8")
    return feitos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--news", default="noticias/news.json", type=Path)
    ap.add_argument("--saida", default="artes", type=Path)
    ap.add_argument("--quantidade", default=12, type=int)
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""),
                    help="dono/repositorio, para mostrar a prévia de cada arte na release")
    args = ap.parse_args(argv)
    feitos = gerar(args.news, args.saida, max(1, args.quantidade), repo=args.repo)
    print(f"{len(feitos)} artes em {args.saida}/")
    return 0 if feitos else 1


if __name__ == "__main__":
    sys.exit(main())
