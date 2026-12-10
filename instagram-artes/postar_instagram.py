#!/usr/bin/env python3
"""Posta sozinho, na conta automática (Órbita News), as artes novas do robô: no Instagram e,
com "facebook": true em postagem.json, também na Página do Facebook dela.

Usa a API do Instagram com login do Facebook (Graph API) e o token do usuário do sistema
"robo-orbita", guardado no segredo INSTAGRAM_TOKEN do repositório. O token vai só no
cabeçalho do pedido: nunca no endereço, no log ou no código. Para o Facebook, o robô pede à
Meta o token da Página com esse token (precisa da permissão pages_manage_posts) e usa o da
Página só na memória, também só no cabeçalho.

A Meta baixa a imagem de um endereço público, então a postagem tem etapas:
  conferir  testa o token e mostra a conta (não posta nada)
  preparar  escolhe as artes e desenha cada uma em <dados>/postar/ (o workflow publica o
            branch artes-dados, e a imagem fica em raw.githubusercontent.com)
  publicar  cria o post de cada arte preparada e anota em <dados>/postados.json

Limites em instagram-artes/postagem.json: quantas por rodada, quantas por dia (a Meta aceita
até 100 a cada 24 horas nesta conta), até quantas horas depois de feita a arte ainda vale postar
(notícia velha não entra) e quantos minutos esperar entre um post e outro da mesma rodada.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import gerar_artes as ga  # noqa: E402

CONFIG = AQUI / "postagem.json"
GRAPH = "https://graph.facebook.com/"     # sem versão: vale a versão padrão do app da Meta
DIAS_NO_REGISTRO = 14
ESPERA_CONTAINER = 5                      # segundos entre as conferências do post em preparo
TENTATIVAS_CONTAINER = 12
# Erros da Meta que valem para a rodada inteira (não adianta tentar a próxima arte).
CODIGOS_PARA_TUDO = {4, 9, 10, 17, 32, 190, 200, 368, 613}


class MetaErro(Exception):
    def __init__(self, mensagem: str, codigo: int | None = None, subcodigo: int | None = None):
        super().__init__(mensagem)
        self.codigo, self.subcodigo = codigo, subcodigo

    @property
    def para_tudo(self) -> bool:
        return self.codigo in CODIGOS_PARA_TUDO or self.subcodigo == 2207042   # 2207042: limite de posts do dia


class Meta:
    """Cliente mínimo da Graph API, com a biblioteca padrão."""

    def __init__(self, token: str, abrir=urllib.request.urlopen, dormir=time.sleep):
        self._token, self._abrir, self._dormir = token, abrir, dormir

    def _pedir(self, metodo: str, caminho: str, dados: dict | None = None) -> dict:
        url = GRAPH + caminho.lstrip("/")
        corpo = None
        if metodo == "GET" and dados:
            url += "?" + urllib.parse.urlencode(dados)
        elif dados is not None:
            corpo = urllib.parse.urlencode(dados).encode("utf-8")
        req = urllib.request.Request(url, data=corpo, method=metodo,
                                     headers={"Authorization": f"Bearer {self._token}"})
        try:
            with self._abrir(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as erro:
            try:
                info = json.loads(erro.read().decode("utf-8")).get("error", {})
            except Exception:
                info = {}
            raise MetaErro(str(info.get("error_user_msg") or info.get("message") or f"HTTP {erro.code}")[:300],
                           info.get("code"), info.get("error_subcode")) from None
        except (urllib.error.URLError, TimeoutError, OSError) as erro:
            raise MetaErro(f"sem conexão com a Meta ({type(erro).__name__})") from None

    def get(self, caminho: str, **campos) -> dict:
        return self._pedir("GET", caminho, campos)

    def post(self, caminho: str, **campos) -> dict:
        return self._pedir("POST", caminho, campos)

    def da_pagina(self, pagina: str) -> "Meta":
        """O mesmo cliente com o token da Página (para postar no Facebook). O token não sai daqui."""
        token = str(self.get(pagina, fields="access_token").get("access_token") or "")
        if not token:
            raise MetaErro("a Meta não deu o token da Página (falta a permissão pages_manage_posts no token "
                           "ou a Página no usuário do sistema)")
        return Meta(token, self._abrir, self._dormir)

    def publicar_no_facebook(self, pagina: str, url_imagem: str, legenda: str) -> dict:
        """Post de foto na Página, com a legenda. Use com o cliente de da_pagina()."""
        r = self.post(f"{pagina}/photos", url=url_imagem, caption=legenda, published="true")
        post = str(r.get("post_id") or r.get("id") or "")
        return {"post": post, "link": f"https://www.facebook.com/{post}" if post else ""}

    def publicar_imagem(self, ig: str, url_imagem: str, legenda: str) -> dict:
        """Cria o post (container), espera a Meta processar a imagem e publica."""
        container = self.post(f"{ig}/media", image_url=url_imagem, caption=legenda)["id"]
        for _ in range(TENTATIVAS_CONTAINER):
            estado = self.get(container, fields="status_code").get("status_code")
            if estado == "FINISHED":
                break
            if estado in ("ERROR", "EXPIRED"):
                raise MetaErro(f"a Meta não aceitou a imagem ({estado})")
            self._dormir(ESPERA_CONTAINER)
        else:
            raise MetaErro("a Meta demorou demais para processar a imagem")
        media = self.post(f"{ig}/media_publish", creation_id=container)["id"]
        try:
            link = self.get(media, fields="permalink").get("permalink", "")
        except MetaErro:
            link = ""
        return {"media": media, "link": link}


def ler_config(caminho: Path = CONFIG) -> dict:
    padrao = {"ligado": True, "pagina": "", "instagram": "", "por_rodada": 3, "por_dia": 25, "horas_max": 8,
              "intervalo_minutos": 0, "facebook": False}
    try:
        padrao.update(json.loads(Path(caminho).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        print("aviso: postagem.json ilegível; usando os limites padrão", file=sys.stderr)
    return padrao


def _data(texto) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def ler_postados(caminho: Path) -> list[dict]:
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
        return [p for p in dados if isinstance(p, dict) and p.get("id")]
    except (OSError, ValueError, TypeError):
        return []


def escolher(itens: list[dict], postados: list[dict], agora: dt.datetime, config: dict) -> list[dict]:
    """As artes que entram nesta rodada: novas, ainda não postadas, dentro dos limites."""
    ja = {p["id"] for p in postados}
    ultimas_24h = sum(1 for p in postados if (_data(p.get("quando")) or agora) > agora - dt.timedelta(hours=24))
    vagas = max(0, min(int(config.get("por_rodada") or 0), int(config.get("por_dia") or 0) - ultimas_24h))
    limite = agora - dt.timedelta(hours=float(config.get("horas_max") or 8))
    candidatas = [i for i in itens
                  if i.get("id") not in ja and i.get("arquivoAuto") and i.get("foto")
                  and (_data(i.get("criadoEm")) or limite) > limite]
    # A rodada mais nova primeiro; dentro dela, legenda da IA e mais pontos na frente.
    candidatas.sort(key=lambda i: (str(i.get("criadoEm") or "")[:13], bool(i.get("ia")), i.get("pontos") or 0),
                    reverse=True)
    return candidatas[:vagas]


def _perfis(dados_artes: dict, perfil_auto_dir: Path | None) -> tuple[dict, dict]:
    principal = (dados_artes.get("perfis") or {}).get("principal") or {}
    de = {"arroba": principal.get("arroba") or ga.PERFIL_PADRAO["arroba"]}
    return de, ga.ler_perfil(perfil_auto_dir, ga.PERFIL_AUTOMATICO_PADRAO)


def preparar(historico: Path, saida: Path, perfil_auto_dir: Path | None = None, config: dict | None = None,
             agora: dt.datetime | None = None) -> list[dict]:
    """Escolhe as artes e desenha cada uma (versão da conta automática) em <dados>/postar/."""
    from PIL import Image
    config = config or ler_config()
    agora = agora or dt.datetime.now(dt.timezone.utc)
    pasta = Path(historico).parent
    destino = pasta / "postar"
    destino.mkdir(parents=True, exist_ok=True)
    for velho in destino.glob("*.jpg"):
        velho.unlink()
    fila: list[dict] = []
    if config.get("ligado"):
        dados_artes = json.loads(Path(historico).read_text(encoding="utf-8"))
        de, perfil_auto = _perfis(dados_artes, perfil_auto_dir)
        postados = ler_postados(pasta / "postados.json")
        for item in escolher(dados_artes.get("itens") or [], postados, agora, config):
            foto = pasta / item["foto"]
            if not foto.exists():
                continue
            arquivo = re.sub(r"[^\w.-]", "", item["arquivoAuto"])
            with Image.open(foto) as base:
                ga.arte(item.get("banner") or item.get("titulo") or "", base, perfil_auto).save(
                    destino / arquivo, quality=92, optimize=True)
            fila.append({"id": item["id"], "arquivo": arquivo, "titulo": item.get("banner") or item.get("titulo") or "",
                         "legenda": ga.legenda_para(item.get("legenda") or "", de, perfil_auto)[:2200]})
    Path(saida).mkdir(parents=True, exist_ok=True)
    (Path(saida) / "postar.json").write_text(json.dumps(fila, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(fila)} arte(s) preparada(s) para postar")
    return fila


def publicar(meta: Meta, historico: Path, saida: Path, repo: str, config: dict | None = None,
             agora: dt.datetime | None = None, dormir=time.sleep) -> list[dict]:
    """Posta as artes preparadas (Instagram e, se ligado, Página do Facebook) e anota cada uma em
    <dados>/postados.json. Um erro do Facebook não para o Instagram, e o contrário também não."""
    config = config or ler_config()
    agora = agora or dt.datetime.now(dt.timezone.utc)
    pasta = Path(historico).parent
    fila = json.loads((Path(saida) / "postar.json").read_text(encoding="utf-8"))
    registro = pasta / "postados.json"
    postados = [p for p in ler_postados(registro)
                if (_data(p.get("quando")) or agora) > agora - dt.timedelta(days=DIAS_NO_REGISTRO)]
    feitos = []
    base = f"https://raw.githubusercontent.com/{repo}/artes-dados/postar/"
    intervalo = max(0.0, float(config.get("intervalo_minutos") or 0)) * 60
    pagina = str(config.get("pagina") or "")
    instagram_ativo, facebook = True, None
    if config.get("facebook") and fila:
        try:
            facebook = meta.da_pagina(pagina)
        except MetaErro as erro:
            print(f"Facebook: não vou postar nesta rodada ({erro})", file=sys.stderr)
    for n, item in enumerate(fila):
        if not instagram_ativo and facebook is None:
            break
        if n and feitos and intervalo:   # espaça os posts da rodada: rajada parece spam
            dormir(intervalo)
        url = base + urllib.parse.quote(item["arquivo"])
        r_ig = r_fb = None
        if instagram_ativo:
            try:
                r_ig = meta.publicar_imagem(str(config["instagram"]), url, item["legenda"])
            except MetaErro as erro:
                print(f"não postei: {item['titulo'][:60]} ({erro})", file=sys.stderr)
                if erro.para_tudo:
                    print("parei a postagem desta rodada (token, permissão ou limite da Meta)", file=sys.stderr)
                    instagram_ativo = False
        if facebook is not None:
            try:
                r_fb = facebook.publicar_no_facebook(pagina, url, item["legenda"])
            except MetaErro as erro:
                print(f"não postei no Facebook: {item['titulo'][:60]} ({erro})", file=sys.stderr)
                if erro.para_tudo:
                    print("parei o Facebook nesta rodada (token, permissão ou limite da Meta)", file=sys.stderr)
                    facebook = None
        if not (r_ig or r_fb):
            continue
        registro_item = {"id": item["id"], "arquivo": item["arquivo"],
                         "quando": agora.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")}
        if r_ig:
            registro_item.update(media=r_ig["media"], link=r_ig["link"])
        if r_fb:
            registro_item.update(facebook=r_fb["post"], link_facebook=r_fb["link"])
        postados.append(registro_item)
        feitos.append(registro_item)
        print(f"postado: {item['titulo'][:70]} {(r_ig or {}).get('link', '')} {(r_fb or {}).get('link', '')}".rstrip())
    registro.write_text(json.dumps(postados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for arquivo in (pasta / "postar").glob("*.jpg"):   # a Meta já copiou: não precisa mais ficar público
        arquivo.unlink()
    return feitos


def conferir(meta: Meta, config: dict | None = None) -> dict:
    """Testa o token: quem é o dono, qual Instagram está ligado à Página e quantos posts ainda cabem hoje."""
    config = config or ler_config()
    eu = meta.get("me", fields="id,name")
    pagina = meta.get(str(config["pagina"]), fields="name,instagram_business_account{id,username}")
    ig = (pagina.get("instagram_business_account") or {})
    resultado = {"token_de": eu.get("name"), "pagina": pagina.get("name"), "instagram": ig.get("username"),
                 "instagram_id": ig.get("id"), "id_configurado": str(config["instagram"])}
    try:
        limite = meta.get(f"{ig.get('id') or config['instagram']}/content_publishing_limit", fields="quota_usage,config")
        dados = (limite.get("data") or [{}])[0]
        resultado["posts_nas_ultimas_24h"] = dados.get("quota_usage")
        resultado["limite_24h"] = (dados.get("config") or {}).get("quota_total")
    except MetaErro as erro:
        resultado["limite_24h"] = f"não consegui ver ({erro})"
    if config.get("facebook"):
        resultado["facebook"] = conferir_facebook(meta, str(config["pagina"]))
    return resultado


def conferir_facebook(meta: Meta, pagina: str) -> str:
    """Diz se o token consegue postar na Página (sem postar nada e sem mostrar token nenhum)."""
    try:
        permissoes = {p.get("permission") for p in meta.get("me/permissions").get("data") or []
                      if p.get("status") == "granted"}
    except MetaErro:
        permissoes = set()          # alguns tokens não listam as permissões: vale o teste do token da Página
    if permissoes and "pages_manage_posts" not in permissoes:
        return "falta a permissão pages_manage_posts no token (gere um token novo com ela)"
    try:
        meta.da_pagina(pagina)
    except MetaErro as erro:
        return f"sem acesso à Página ({erro})"
    return "pronto para postar na Página"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("etapa", choices=["conferir", "preparar", "publicar"])
    ap.add_argument("--historico", default="dados/artes.json", type=Path)
    ap.add_argument("--saida", default="saida", type=Path)
    ap.add_argument("--perfil-auto", default=None, type=Path)
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    args = ap.parse_args(argv)
    config = ler_config()
    if args.etapa == "preparar":
        preparar(args.historico, args.saida, args.perfil_auto, config)
        return 0
    token = (os.environ.get("INSTAGRAM_TOKEN") or "").strip()
    if not token:
        print("Sem o segredo INSTAGRAM_TOKEN: nada é postado.")
        return 0
    meta = Meta(token)
    try:
        if args.etapa == "conferir":
            r = conferir(meta, config)
            for chave, valor in r.items():
                print(f"{chave}: {valor}")
            if r.get("instagram_id") and str(r["instagram_id"]) != str(config["instagram"]):
                print("aviso: o Instagram ligado à Página tem outro ID; corrija 'instagram' em postagem.json")
            return 0 if r.get("instagram_id") else 1
        feitos = publicar(meta, args.historico, args.saida, args.repo, config)
        print(f"{len(feitos)} post(s) nesta rodada")
        return 0
    except MetaErro as erro:
        print(f"a Meta recusou: {erro} (código {erro.codigo})", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
