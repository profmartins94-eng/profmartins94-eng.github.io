"""Testes da postagem automática na conta Órbita News (sem falar com a Meta de verdade).

Rode da raiz do repositório:  python3 -m unittest discover -s instagram-artes -p 'test_*.py'
"""
import datetime as dt
import io
import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import postar_instagram as pi  # noqa: E402

try:
    from PIL import Image
    pi.ga._fonte_arquivo("Bold")
    TEM_PILLOW = True
except Exception:
    TEM_PILLOW = False

AGORA = dt.datetime(2026, 12, 9, 15, tzinfo=dt.timezone.utc)
CONFIG = {"ligado": True, "pagina": "111", "instagram": "999", "por_rodada": 3, "por_dia": 25, "horas_max": 8}


def item(n, horas_atras=1, **extra):
    base = {"id": f"radar-{n:016x}", "arquivo": f"a{n}.jpg", "arquivoAuto": f"a{n}-auto.jpg", "foto": f"fotos/a{n}.jpg",
            "titulo": f"Notícia {n}", "banner": f"Banner {n}", "pontos": n, "ia": False,
            "criadoEm": (AGORA - dt.timedelta(hours=horas_atras)).isoformat().replace("+00:00", "Z"),
            "legenda": f"Legenda {n}\n\n#marvel #mcu #cinema #filmes #geekemorbita"}
    base.update(extra)
    return base


class Resposta:
    def __init__(self, dados):
        self.dados = json.dumps(dados).encode()

    def read(self):
        return self.dados

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class MetaFalsa:
    """Responde como a Graph API e guarda cada pedido."""

    def __init__(self, erros=None, estados=("FINISHED",), da_pagina=True,
                 permissoes=("instagram_content_publish", "pages_manage_posts", "pages_read_engagement")):
        self.pedidos, self.erros, self.estados = [], dict(erros or {}), list(estados)
        self.n = self.fotos = 0
        self.da_pagina, self.permissoes = da_pagina, list(permissoes)

    def __call__(self, req, timeout=None):
        url = urllib.parse.urlsplit(req.full_url)
        corpo = dict(urllib.parse.parse_qsl(req.data.decode())) if req.data else dict(urllib.parse.parse_qsl(url.query))
        self.pedidos.append((req.get_method(), url.path, corpo, req.get_header("Authorization"), req.full_url))
        for trecho, (codigo, erro) in list(self.erros.items()):
            if trecho in url.path:
                raise urllib.error.HTTPError(req.full_url, codigo, "erro", {}, io.BytesIO(json.dumps({"error": erro}).encode()))
        if "content_publishing_limit" in url.path:
            return Resposta({"data": [{"quota_usage": 2, "config": {"quota_total": 50}}]})
        if url.path.endswith("/media"):
            self.n += 1
            return Resposta({"id": f"cont{self.n}"})
        if url.path.endswith("/media_publish"):
            return Resposta({"id": "m" + corpo["creation_id"]})
        if "/cont" in url.path:
            return Resposta({"status_code": self.estados.pop(0) if len(self.estados) > 1 else self.estados[0]})
        if "/mcont" in url.path:
            return Resposta({"permalink": "https://www.instagram.com/p/xyz/"})
        if url.path.endswith("/111/photos"):
            self.fotos += 1
            return Resposta({"id": f"foto{self.fotos}", "post_id": f"111_post{self.fotos}"})
        if url.path.endswith("/me/permissions"):
            return Resposta({"data": [{"permission": p, "status": "granted"} for p in self.permissoes]})
        if url.path.endswith("/111") and "access_token" in corpo.get("fields", ""):
            return Resposta({"id": "111", "access_token": "TOKEN-DA-PAGINA"} if self.da_pagina else {"id": "111"})
        if url.path.endswith("/me"):
            return Resposta({"id": "1", "name": "robo-orbita"})
        if url.path.endswith("/111"):
            return Resposta({"name": "Órbita News", "instagram_business_account": {"id": "999", "username": "orbitanewsbr"}})
        return Resposta({})


class Escolha(unittest.TestCase):
    def test_novas_e_nao_postadas_com_ia_e_pontos_na_frente(self):
        itens = [item(1), item(2, ia=True), item(3), item(4, horas_atras=20), item(5)]
        postados = [{"id": item(5)["id"], "quando": "2026-12-09T10:00:00Z"}]
        escolhidas = pi.escolher(itens, postados, AGORA, CONFIG)
        self.assertEqual([i["arquivo"] for i in escolhidas], ["a2.jpg", "a3.jpg", "a1.jpg"])   # a4 é velha, a5 já foi

    def test_respeita_limite_por_rodada_e_por_dia(self):
        itens = [item(n) for n in range(1, 10)]
        self.assertEqual(len(pi.escolher(itens, [], AGORA, CONFIG)), 3)
        quase = [{"id": f"x{n}", "quando": "2026-12-09T12:00:00Z"} for n in range(24)]
        self.assertEqual(len(pi.escolher(itens, quase, AGORA, CONFIG)), 1)
        cheio = quase + [{"id": "y", "quando": "2026-12-09T12:00:00Z"}]
        self.assertEqual(pi.escolher(itens, cheio, AGORA, CONFIG), [])
        ontem = [{"id": f"z{n}", "quando": "2026-12-08T10:00:00Z"} for n in range(30)]
        self.assertEqual(len(pi.escolher(itens, ontem, AGORA, CONFIG)), 3)         # o que passou de 24 h não conta

    def test_sem_versao_da_conta_automatica_nao_entra(self):
        self.assertEqual(pi.escolher([item(1, arquivoAuto=""), item(2, foto="")], [], AGORA, CONFIG), [])

    def test_desligado_nao_prepara_nada(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "artes.json").write_text(json.dumps({"itens": [item(1)]}), encoding="utf-8")
            fila = pi.preparar(Path(tmp) / "artes.json", Path(tmp) / "saida", config=dict(CONFIG, ligado=False), agora=AGORA)
            self.assertEqual(fila, [])


class Publicacao(unittest.TestCase):
    def fila(self, tmp, n=2):
        pasta = Path(tmp) / "dados"
        (pasta / "postar").mkdir(parents=True)
        fila = []
        for i in range(1, n + 1):
            (pasta / "postar" / f"a{i}-auto.jpg").write_bytes(b"jpg")
            fila.append({"id": f"radar-{i}", "arquivo": f"a{i}-auto.jpg", "titulo": f"Notícia {i}", "legenda": f"Legenda {i} #orbitanewsbr"})
        (Path(tmp) / "saida").mkdir()
        (Path(tmp) / "saida" / "postar.json").write_text(json.dumps(fila), encoding="utf-8")
        return pasta / "artes.json"

    def test_cria_espera_publica_e_anota(self):
        meta = MetaFalsa(estados=["IN_PROGRESS", "FINISHED"])
        with tempfile.TemporaryDirectory() as tmp:
            historico = self.fila(tmp)
            feitos = pi.publicar(pi.Meta("TOKEN-SECRETO", abrir=meta, dormir=lambda s: None), historico,
                                 Path(tmp) / "saida", "dono/repo", CONFIG, AGORA)
            self.assertEqual([f["media"] for f in feitos], ["mcont1", "mcont2"])
            self.assertEqual(feitos[0]["link"], "https://www.instagram.com/p/xyz/")
            criar = [p for p in meta.pedidos if p[1].endswith("/999/media")][0]
            self.assertEqual(criar[2]["image_url"], "https://raw.githubusercontent.com/dono/repo/artes-dados/postar/a1-auto.jpg")
            self.assertEqual(criar[2]["caption"], "Legenda 1 #orbitanewsbr")
            for metodo, _, _, cabecalho, url in meta.pedidos:
                self.assertEqual(cabecalho, "Bearer TOKEN-SECRETO")       # o token vai só no cabeçalho
                self.assertNotIn("TOKEN-SECRETO", url)
            registro = json.loads((historico.parent / "postados.json").read_text(encoding="utf-8"))
            self.assertEqual([r["id"] for r in registro], ["radar-1", "radar-2"])
            self.assertEqual(list((historico.parent / "postar").glob("*.jpg")), [])   # imagens já postadas saem

    def test_token_invalido_para_a_rodada(self):
        meta = MetaFalsa(erros={"/media": (400, {"message": "Invalid OAuth access token", "code": 190})})
        with tempfile.TemporaryDirectory() as tmp:
            historico = self.fila(tmp, 3)
            feitos = pi.publicar(pi.Meta("T", abrir=meta, dormir=lambda s: None), historico, Path(tmp) / "saida", "d/r", CONFIG, AGORA)
            self.assertEqual(feitos, [])
            self.assertEqual(len(meta.pedidos), 1)                         # não tenta as outras

    def test_erro_de_uma_imagem_nao_para_as_outras(self):
        meta = MetaFalsa(estados=["ERROR", "FINISHED"])
        with tempfile.TemporaryDirectory() as tmp:
            historico = self.fila(tmp, 2)
            feitos = pi.publicar(pi.Meta("T", abrir=meta, dormir=lambda s: None), historico, Path(tmp) / "saida", "d/r", CONFIG, AGORA)
            self.assertEqual([f["id"] for f in feitos], ["radar-2"])

    def test_espaca_os_posts_da_rodada(self):
        esperas = []
        meta = MetaFalsa()
        with tempfile.TemporaryDirectory() as tmp:
            historico = self.fila(tmp, 3)
            feitos = pi.publicar(pi.Meta("T", abrir=meta, dormir=lambda s: None), historico, Path(tmp) / "saida", "d/r",
                                 dict(CONFIG, intervalo_minutos=3), AGORA, dormir=esperas.append)
            self.assertEqual(len(feitos), 3)
            self.assertEqual(esperas, [180, 180])                     # entre os posts, não antes do primeiro

    def publicar_com_facebook(self, meta, tmp, n=2, **config):
        import contextlib
        historico = self.fila(tmp, n)
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(saida):
            feitos = pi.publicar(pi.Meta("TOKEN-DO-ROBO", abrir=meta, dormir=lambda s: None), historico, Path(tmp) / "saida",
                                 "dono/repo", dict(CONFIG, facebook=True, **config), AGORA, dormir=lambda s: None)
        return feitos, historico, saida.getvalue()

    def test_posta_tambem_na_pagina_do_facebook(self):
        meta = MetaFalsa()
        with tempfile.TemporaryDirectory() as tmp:
            feitos, historico, log = self.publicar_com_facebook(meta, tmp)
            fotos = [p for p in meta.pedidos if p[1].endswith("/111/photos")]
            self.assertEqual(len(fotos), 2)
            self.assertEqual(fotos[0][2]["url"], "https://raw.githubusercontent.com/dono/repo/artes-dados/postar/a1-auto.jpg")
            self.assertEqual(fotos[0][2]["caption"], "Legenda 1 #orbitanewsbr")
            for metodo, caminho, _, cabecalho, url in meta.pedidos:
                esperado = "Bearer TOKEN-DA-PAGINA" if caminho.endswith("/photos") else "Bearer TOKEN-DO-ROBO"
                self.assertEqual(cabecalho, esperado, caminho)           # cada token só no cabeçalho, e o certo
                self.assertNotIn("TOKEN", url)
            self.assertNotIn("TOKEN-DA-PAGINA", log)                     # o token da Página não vai para o log
            self.assertEqual([(f["media"], f["facebook"], f["link_facebook"]) for f in feitos],
                             [("mcont1", "111_post1", "https://www.facebook.com/111_post1"),
                              ("mcont2", "111_post2", "https://www.facebook.com/111_post2")])
            registro = json.loads((historico.parent / "postados.json").read_text(encoding="utf-8"))
            self.assertEqual([r["facebook"] for r in registro], ["111_post1", "111_post2"])

    def test_sem_acesso_a_pagina_o_instagram_segue(self):
        meta = MetaFalsa(da_pagina=False)
        with tempfile.TemporaryDirectory() as tmp:
            feitos, _, log = self.publicar_com_facebook(meta, tmp)
            self.assertEqual([f["media"] for f in feitos], ["mcont1", "mcont2"])
            self.assertFalse(any(p[1].endswith("/photos") for p in meta.pedidos))
            self.assertTrue(all("facebook" not in f for f in feitos))
            self.assertIn("Facebook: não vou postar", log)

    def test_erro_do_facebook_nao_para_o_instagram(self):
        meta = MetaFalsa(erros={"/photos": (403, {"message": "Permissions error", "code": 200})})
        with tempfile.TemporaryDirectory() as tmp:
            feitos, _, _ = self.publicar_com_facebook(meta, tmp, n=3)
            self.assertEqual(len(feitos), 3)                             # o Instagram postou as três
            self.assertEqual(len([p for p in meta.pedidos if p[1].endswith("/photos")]), 1)   # o Facebook parou no 1º erro
            self.assertTrue(all("facebook" not in f for f in feitos))

    def test_instagram_barrado_o_facebook_segue(self):
        meta = MetaFalsa(erros={"/media": (400, {"message": "limite", "code": 4})})
        with tempfile.TemporaryDirectory() as tmp:
            feitos, _, _ = self.publicar_com_facebook(meta, tmp, n=3)
            self.assertEqual([f["facebook"] for f in feitos], ["111_post1", "111_post2", "111_post3"])
            self.assertTrue(all("media" not in f for f in feitos))
            self.assertEqual(len([p for p in meta.pedidos if p[1].endswith("/media")]), 1)   # o Instagram parou no 1º erro

    def test_conferir_diz_se_da_para_postar_no_facebook(self):
        ok = pi.conferir(pi.Meta("T", abrir=MetaFalsa()), dict(CONFIG, facebook=True))
        self.assertEqual(ok["facebook"], "pronto para postar na Página")
        sem = pi.conferir(pi.Meta("T", abrir=MetaFalsa(permissoes=("instagram_content_publish",))), dict(CONFIG, facebook=True))
        self.assertIn("pages_manage_posts", sem["facebook"])
        self.assertNotIn("facebook", pi.conferir(pi.Meta("T", abrir=MetaFalsa()), CONFIG))

    def test_facebook_ligado_na_conta_automatica(self):
        self.assertTrue(pi.ler_config()["facebook"])

    def test_limites_no_maximo_da_meta(self):
        config = pi.ler_config()
        self.assertLessEqual(config["por_dia"], 100)                 # a Meta aceita até 100 por 24 h nesta conta
        # Com ~95 por dia a Meta travou a conta de desenvolvedor (10/dez/2026); o dono baixou para 40.
        self.assertLessEqual(config["por_dia"], 40)
        self.assertGreaterEqual(config["intervalo_minutos"], 5)
        self.assertGreater(config["intervalo_minutos"], 0)
        self.assertLessEqual(config["por_rodada"] * config["intervalo_minutos"], 45)   # cabe no tempo do workflow

    def test_registro_guarda_so_duas_semanas(self):
        meta = MetaFalsa()
        with tempfile.TemporaryDirectory() as tmp:
            historico = self.fila(tmp, 1)
            (historico.parent / "postados.json").write_text(json.dumps([
                {"id": "velho", "quando": "2026-11-01T10:00:00Z"}, {"id": "recente", "quando": "2026-12-08T10:00:00Z"}]))
            pi.publicar(pi.Meta("T", abrir=meta, dormir=lambda s: None), historico, Path(tmp) / "saida", "d/r", CONFIG, AGORA)
            ids = [r["id"] for r in json.loads((historico.parent / "postados.json").read_text())]
            self.assertEqual(ids, ["recente", "radar-1"])

    def test_conferir_mostra_a_conta_e_o_limite(self):
        r = pi.conferir(pi.Meta("T", abrir=MetaFalsa()), CONFIG)
        self.assertEqual((r["instagram"], r["instagram_id"], r["limite_24h"]), ("orbitanewsbr", "999", 50))

    def test_sem_token_nao_posta(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"INSTAGRAM_TOKEN": ""}):
            self.assertEqual(pi.main(["publicar"]), 0)


@unittest.skipUnless(TEM_PILLOW, "precisa do Pillow e da fonte Inter")
class Preparo(unittest.TestCase):
    def test_desenha_a_arte_da_conta_automatica_e_troca_a_hashtag(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "dados"
            (pasta / "fotos").mkdir(parents=True)
            Image.new("RGB", (1600, 900), (20, 60, 120)).save(pasta / "fotos" / "a1.jpg")
            (pasta / "artes.json").write_text(json.dumps({
                "perfis": {"principal": {"arroba": "@geekemorbita"}}, "itens": [item(1)]}), encoding="utf-8")
            fila = pi.preparar(pasta / "artes.json", Path(tmp) / "saida", None, CONFIG, AGORA)
            self.assertEqual(len(fila), 1)
            self.assertTrue(fila[0]["legenda"].endswith("#filmes #orbitanewsbr"))
            im = Image.open(pasta / "postar" / "a1-auto.jpg")
            self.assertEqual(im.size, (1080, 1350))
            self.assertEqual(json.loads((Path(tmp) / "saida" / "postar.json").read_text())[0]["arquivo"], "a1-auto.jpg")


if __name__ == "__main__":
    unittest.main()
