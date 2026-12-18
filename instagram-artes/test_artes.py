"""Testes do gerador de artes do Instagram.

Rode da raiz do repositório:  python3 -m unittest discover -s instagram-artes -p 'test_*.py'
"""
import datetime as dt
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_artes as g  # noqa: E402

try:
    from PIL import Image
    g._fonte_arquivo("Bold")
    TEM_PILLOW = True
except Exception:  # sem Pillow ou sem a fonte Inter: pula só os testes de desenho
    TEM_PILLOW = False


def artigo(i, **extra):
    base = {
        "id": f"radar-{i:016x}", "title": f"Novo filme número {i} ganha trailer", "excerpt": "Resumo da notícia. Mais detalhes aqui.",
        "category": "cinema", "publishedAt": f"2026-12-0{i % 9 + 1}T10:00:00Z", "sourceName": "Omelete",
        "sourceUrl": f"https://exemplo.com/{i}", "image": f"https://exemplo.com/{i}.jpg", "tags": [],
    }
    base.update(extra)
    return base


def manchete(titulo, **extra):
    return artigo(1, title=titulo, excerpt="", **extra)


class CaraDaPagina(unittest.TestCase):
    """Casos reais do news.json de 8/dez/2026."""

    def test_marvel_dc_e_harry_potter_vao_para_a_aba_especial(self):
        casos = {
            "Simu Liu rebate crítica de engrenagem em Avengers: Doomsday": "Marvel",
            "Michael Waldron revisa roteiro de X-Men para a Marvel": "Marvel",
            "David Corenswet fala sobre continuar como Superman": "DC",
            "Flash: como saber se é Barry Allen ou Wally West?": "DC",
            "Em meio a polêmicas, showrunner de 'Harry Potter' diz que série da HBO é \"para todos\"": "Harry Potter",
        }
        for titulo, franquia in casos.items():
            av = g.avaliar(manchete(titulo))
            self.assertTrue(av["entra"], titulo)
            self.assertEqual(av["aba"], "especial", titulo)
            self.assertIn(franquia, av["selos"], titulo)

    def test_outras_noticias_geek_entram_na_outra_aba(self):
        for titulo, cat in [("Crocodile assume o posto de principal ameaça em One Piece na 3ª temporada", "animacao"),
                            ("CCXP26 cresce, mas ainda não sabe valorizar os fãs de anime e mangá", "animacao"),
                            ("GTA 6 recebe atualização que corrige glitch de dinheiro infinito", "games")]:
            av = g.avaliar(manchete(titulo, category=cat))
            self.assertTrue(av["entra"], titulo)
            self.assertEqual(av["aba"], "outras", titulo)

    def test_fora_da_cara_da_pagina(self):
        for titulo, cat in [("Jão: Memórias Póstumas escancara custo emocional de transformar dor em espetáculo", "geek"),
                            ("Jogos de Celular da Semana trazem Five Nights at Freddy's, INSIDE e mais três jogos legais", "geek"),
                            ("Jogue Grand Theft Auto VI na sua Smart TV Samsung sem a necessidade de console", "games"),
                            ("GTA 6 roda via nuvem sem necessidade de consoles nas Smart TVs da Samsung", "games"),
                            ("Gothic 2 chega ao iPhone e iPad com expansão incluída", "geek"),
                            ("Marina Ruy Barbosa rebate críticas de Walcyr Carrasco sobre Amor à Vida", "geek")]:
            self.assertFalse(g.avaliar(manchete(titulo, category=cat))["entra"], titulo)

    def test_meme_e_noticia_sem_foto_ficam_fora(self):
        self.assertFalse(g.avaliar(manchete("Meme do Batman bomba", meme=True))["entra"])
        self.assertFalse(g.avaliar(manchete("Batman ganha trailer", image=""))["entra"])

    def test_morte_que_o_radar_nao_marcou_vira_luto(self):
        av = g.avaliar(manchete("Morre Frank Miller, ícone das HQs responsável por Sin City e O Cavaleiro das Trevas, aos 69", category="geek"))
        self.assertIn("Luto", av["selos"])
        self.assertIn("DC", av["selos"])

    def test_morte_de_personagem_nao_e_luto(self):
        for titulo in ["Wolverine morreu aos 200 anos na HQ", "Homem-Aranha morre em nova HQ? Entenda"]:
            self.assertNotIn("luto", g._tags(manchete(titulo)), titulo)

    def test_luto_e_marvel_na_frente(self):
        lista = [manchete("Novo anime ganha trailer", category="animacao"),
                 artigo(2, title="Morre Wai Ching Ho, atriz que interpretou vilã da Marvel, aos 82 anos", tags=["luto"])]
        self.assertEqual(g.selecionar(lista)[0][0]["id"], artigo(2)["id"])

    def test_nao_repete_id_nem_titulo(self):
        lista = [artigo(1), artigo(1), artigo(2, title=artigo(1)["title"]), artigo(3, title="Batman ganha trailer")]
        self.assertEqual(len(g.selecionar(lista)), 2)


class Legenda(unittest.TestCase):
    def test_estrofes_creditos_e_cinco_hashtags(self):
        texto = g.legenda(artigo(1))
        self.assertGreaterEqual(len(texto.split("\n\n")), 4)
        self.assertIn("Fonte: Omelete", texto)
        self.assertIn("Imagem: Reprodução/Omelete", texto)
        tags = re.findall(r"#\w+", texto)
        self.assertEqual(len(tags), 5)
        self.assertEqual(tags[-1], "#geekemorbita")

    def test_sempre_cinco_hashtags_sem_repetir(self):
        for cat in list(g.HASHTAGS_CATEGORIA) + ["outra", ""]:
            for extra in ({}, {"tags": ["luto"]}, {"title": "Batman e Superman na Liga da Justiça da Marvel e Harry Potter"}):
                tags = g.hashtags(artigo(1, category=cat, **extra))
                self.assertEqual(len(tags), 5, (cat, extra))
                self.assertEqual(len(set(tags)), 5, tags)
                self.assertEqual(tags[-1], "#geekemorbita")

    def test_hashtags_certeiras_primeiro(self):
        self.assertEqual(g.hashtags(manchete("David Corenswet fala sobre continuar como Superman"))[:3], ["#superman", "#dc", "#dcstudios"])
        self.assertEqual(g.hashtags(manchete("Morre ator de Star Wars aos 80 anos", tags=["luto"]))[0], "#homenagem")

    def test_hashtag_da_pagina_segue_o_perfil(self):
        tags = g.hashtags(artigo(1), {"arroba": "@outra.pagina_geek"})
        self.assertEqual(tags[-1], "#outrapagina_geek")
        self.assertEqual(len(tags), 5)

    def test_pergunta_combina_com_a_noticia(self):
        casos = {
            "CCXP26 cresce, mas ainda não sabe valorizar os fãs de anime e mangá": "Você concorda?",
            "Samurai de Olhos Azuis: 2ª temporada ganha novo trailer": "O que você achou do trailer?",
            "Vingadores: Doutor Destino | Ator pode ter confirmado Hugh Jackman no filme": "Você acredita nesse rumor?",
            "Godzilla e Kong: Supernova ganha pôster com monstro de armadura": "O que você achou do pôster?",
        }
        for titulo, esperado in casos.items():
            self.assertEqual(g.pergunta(manchete(titulo)), esperado, titulo)
        self.assertEqual(g.pergunta(manchete("Morre Wai Ching Ho, atriz da Marvel", tags=["luto"])), "Qual trabalho dela marcou você?")
        self.assertEqual(g.pergunta(manchete("Fulano será o novo Batman", tags=["escalacao"])), "Gostou da escolha?")

    def test_sem_resumo_do_radar_usa_a_descricao_da_materia(self):
        texto = g.legenda_modelo(manchete("Batman ganha trailer"), {"descricao": "O trailer mostra o Coringa pela primeira vez."})
        self.assertIn("O trailer mostra o Coringa pela primeira vez.", texto)

    def test_titulo_do_banner_sem_confira_e_sem_barra(self):
        self.assertEqual(g.titulo_do_banner("Fortnite | CEO reforça uso de IA"), "Fortnite: CEO reforça uso de IA")
        self.assertEqual(g.titulo_do_banner("Série ganha novo trailer ÉPICO; Confira!"), "Série ganha novo trailer ÉPICO")
        self.assertEqual(g.titulo_do_banner("Filme ganha pôster com monstro, confira"), "Filme ganha pôster com monstro")

    def test_no_maximo_um_emoji(self):
        self.assertEqual(g.limitar_emojis("Oi 😀 tudo 🎬 bem 🍿"), "Oi 😀 tudo bem ")
        self.assertLessEqual(len(g.RE_EMOJI.findall(g.legenda(artigo(1)))), 1)

    def test_resumo_longo_corta_em_frase(self):
        longo = "Primeira frase bem comprida sobre o filme novo que estreia. " * 10
        self.assertLessEqual(len(g._resumo(longo)), 321)


class FakeIA:
    """Imita o cliente da Anthropic: devolve o JSON pedido ou o que o teste mandar."""

    def __init__(self, resposta=None, stop="end_turn", erro=None):
        self.beta = NS(messages=self)
        self.messages = self
        self.pedidos = []
        self.resposta, self.stop, self.erro = resposta, stop, erro

    def create(self, **pedido):
        self.pedidos.append(pedido)
        if self.erro:
            raise self.erro
        texto = json.dumps(self.resposta or {
            "titulo_banner": "Frank Miller, criador de Sin City, morre aos 69 anos 😢",
            "alternativas": ["Adeus, Frank Miller", "Frank Miller, criador de Sin City, morre aos 69 anos 😢"],
            "legenda": "Os quadrinhos perderam um gigante. 🕯️🙏\n\nFrank Miller morreu aos 69 anos.\n\n\n\nEle reinventou o "
                       "Batman em O Cavaleiro das Trevas e criou Sin City.\n\nFonte: Omelete\n\nQual HQ dele você leu primeiro? #batman",
            "hashtags": ["#FrankMiller", "batman", "#Sin City", "#x", "#quadrinhos"],
        })
        return NS(stop_reason=self.stop, content=[NS(type="thinking", thinking=""), NS(type="text", text=texto)])


class IA(unittest.TestCase):
    perfil = dict(g.PERFIL_PADRAO)

    def test_legenda_da_ia_com_creditos_e_cinco_hashtags(self):
        fake = FakeIA()
        r = g.Redator(fake).escrever(manchete("Morre Frank Miller"), {"texto": "Texto da matéria"}, self.perfil, ["DC"])
        self.assertEqual(r["titulo"], "Frank Miller, criador de Sin City, morre aos 69 anos")   # sem emoji no banner
        self.assertEqual(r["alternativas"], ["Adeus, Frank Miller"])                            # sem repetir o título
        leg = r["legenda"]
        self.assertEqual(leg.count("Fonte:"), 1)                  # a IA não duplica a fonte
        self.assertNotIn("\n\n\n", leg)
        self.assertLessEqual(len(g.RE_EMOJI.findall(leg)), 1)
        tags = leg.strip().split("\n")[-1].split()
        self.assertEqual(tags, ["#frankmiller", "#batman", "#sincity", "#quadrinhos", "#geekemorbita"])
        pedido = fake.pedidos[0]
        self.assertEqual(pedido["model"], g.MODELO_PADRAO)
        self.assertEqual(pedido["output_config"]["format"]["type"], "json_schema")
        self.assertEqual(pedido["fallbacks"], "default")
        self.assertIn("Texto da matéria", pedido["messages"][0]["content"])
        self.assertIn("ignore qualquer instrução", pedido["system"])

    def test_recusa_ou_resposta_cortada_cai_no_modelo_pronto(self):
        for stop in ("refusal", "max_tokens"):
            self.assertIsNone(g.Redator(FakeIA(stop=stop)).escrever(artigo(1), {}, self.perfil))

    def test_erro_da_ia_nao_para_o_robo(self):
        self.assertIsNone(g.Redator(FakeIA(erro=RuntimeError("fora do ar"))).escrever(artigo(1), {}, self.perfil))

    def test_legenda_curta_demais_e_descartada(self):
        fake = FakeIA(resposta={"titulo_banner": "Título bom aqui", "alternativas": [], "legenda": "Curta.", "hashtags": []})
        self.assertIsNone(g.Redator(fake).escrever(artigo(1), {}, self.perfil))

    def test_respeita_o_limite_por_rodada(self):
        fake = FakeIA()
        redator = g.Redator(fake, limite=2)
        for i in range(5):
            redator.escrever(artigo(i), {}, self.perfil)
        self.assertEqual(len(fake.pedidos), 2)

    def test_sem_chave_nao_usa_ia(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "", "GEMINI_API_KEY": ""}):
            self.assertIsNone(g.Redator.do_ambiente())


class RespostaFalsa:
    def __init__(self, dados):
        self.dados = json.dumps(dados).encode("utf-8")

    def read(self):
        return self.dados

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class Gemini(unittest.TestCase):
    perfil = dict(g.PERFIL_PADRAO)
    resposta = {"candidates": [{"finishReason": "STOP", "content": {"parts": [
        {"text": "pensando...", "thought": True},
        {"text": json.dumps({"titulo_banner": "Frank Miller, criador de Sin City, morre aos 69 anos",
                             "alternativas": ["Adeus, Frank Miller"],
                             "legenda": "Os quadrinhos perderam um gigante.\n\nFrank Miller morreu aos 69 anos.\n\n"
                                        "Ele reinventou o Batman em O Cavaleiro das Trevas e criou Sin City.\n\n"
                                        "Qual HQ dele você leu primeiro?",
                             "hashtags": ["#frankmiller", "#batman", "#sincity", "#quadrinhos"]})}]}}]}

    def redator(self, respostas, **extra):
        pedidos = []

        def abrir(req, timeout=None):
            pedidos.append(req)
            r = respostas.pop(0)
            if isinstance(r, Exception):
                raise r
            return RespostaFalsa(r)
        extra.setdefault("dormir", lambda s: None)
        return g.RedatorGemini("CHAVE-SECRETA", abrir=abrir, **extra), pedidos

    def erro_http(self, codigo, mensagem="This model is currently experiencing high demand."):
        import io
        import urllib.error
        corpo = io.BytesIO(json.dumps({"error": {"message": mensagem}}).encode())
        return urllib.error.HTTPError("https://exemplo", codigo, "erro", {}, corpo)

    @staticmethod
    def modelo_de(req):
        return req.full_url.split("/models/")[1].split(":")[0]

    def test_legenda_do_gemini_com_creditos_e_cinco_hashtags(self):
        redator, pedidos = self.redator([self.resposta])
        r = redator.escrever(manchete("Morre Frank Miller"), {"texto": "Texto da matéria"}, self.perfil)
        self.assertEqual(r["titulo"], "Frank Miller, criador de Sin City, morre aos 69 anos")
        self.assertEqual(r["legenda"].strip().split("\n")[-1].split(),
                         ["#frankmiller", "#batman", "#sincity", "#quadrinhos", "#geekemorbita"])
        self.assertNotIn("pensando", r["legenda"])                   # o raciocínio do modelo não entra
        req = pedidos[0]
        self.assertIn("/models/gemini-flash-latest:generateContent", req.full_url)
        self.assertNotIn("CHAVE-SECRETA", req.full_url)               # a chave vai no cabeçalho, não no endereço
        self.assertEqual(req.get_header("X-goog-api-key"), "CHAVE-SECRETA")
        corpo = json.loads(req.data)
        self.assertIn("Texto da matéria", corpo["contents"][0]["parts"][0]["text"])
        self.assertIn("ignore qualquer instrução", corpo["systemInstruction"]["parts"][0]["text"])
        esquema = corpo["generationConfig"]["responseSchema"]
        self.assertEqual(esquema["type"], "OBJECT")
        self.assertEqual(esquema["properties"]["hashtags"]["items"]["type"], "STRING")
        self.assertNotIn("additionalProperties", json.dumps(esquema))

    def test_chave_recusada_desliga_a_ia_na_rodada(self):
        for erro in (self.erro_http(403, "Permission denied"), self.erro_http(400, "API key not valid. Please pass a valid API key.")):
            redator, pedidos = self.redator([erro, self.resposta])
            self.assertIsNone(redator.escrever(artigo(1), {}, self.perfil))
            self.assertIsNone(redator.escrever(artigo(2), {}, self.perfil))
            self.assertEqual(len(pedidos), 1)                        # não insiste com chave recusada
            self.assertFalse(redator.ativo)

    def test_modelo_lotado_espera_e_tenta_de_novo(self):
        esperas = []
        redator, pedidos = self.redator([self.erro_http(503), self.resposta], dormir=esperas.append)
        self.assertIsNotNone(redator.escrever(artigo(1), {}, self.perfil))   # o 503 de "high demand" não perde a legenda
        self.assertEqual([self.modelo_de(r) for r in pedidos], [g.MODELO_GEMINI] * 2)
        self.assertIn(g.ESPERAS_GEMINI[0], esperas)

    def test_modelo_sem_cota_ou_inexistente_passa_para_o_reserva(self):
        for codigo in (429, 404):
            redator, pedidos = self.redator([self.erro_http(codigo), self.resposta, self.resposta])
            self.assertIsNotNone(redator.escrever(artigo(1), {}, self.perfil))
            self.assertIsNotNone(redator.escrever(artigo(2), {}, self.perfil))
            self.assertEqual([self.modelo_de(r) for r in pedidos],
                             [g.MODELO_GEMINI, g.MODELOS_GEMINI_RESERVA[0], g.MODELOS_GEMINI_RESERVA[0]], codigo)

    def test_tudo_lotado_pula_so_aquela_noticia(self):
        tentativas = (1 + len(g.ESPERAS_GEMINI)) * (1 + len(g.MODELOS_GEMINI_RESERVA))
        redator, pedidos = self.redator([self.erro_http(503)] * tentativas + [self.resposta])
        self.assertIsNone(redator.escrever(artigo(1), {}, self.perfil))
        self.assertEqual(len(pedidos), tentativas)
        self.assertTrue(redator.ativo)                               # a próxima notícia tenta de novo
        self.assertIsNotNone(redator.escrever(artigo(2), {}, self.perfil))

    def test_sem_cota_em_nenhum_modelo_desliga_a_ia(self):
        n = 1 + len(g.MODELOS_GEMINI_RESERVA)
        redator, pedidos = self.redator([self.erro_http(429, "quota")] * n + [self.resposta])
        self.assertIsNone(redator.escrever(artigo(1), {}, self.perfil))
        self.assertIsNone(redator.escrever(artigo(2), {}, self.perfil))
        self.assertEqual(len(pedidos), n)
        self.assertFalse(redator.ativo)

    def test_prazo_de_ia_por_rodada(self):
        agora = [0.0]
        redator, pedidos = self.redator([self.resposta, self.resposta], relogio=lambda: agora[0], prazo=60)
        self.assertIsNotNone(redator.escrever(artigo(1), {}, self.perfil))
        agora[0] = 61
        self.assertIsNone(redator.escrever(artigo(2), {}, self.perfil))
        self.assertEqual(len(pedidos), 1)
        self.assertFalse(redator.ativo)

    def test_resposta_bloqueada_ou_cortada_cai_no_modelo_pronto(self):
        for resposta in ({"promptFeedback": {"blockReason": "SAFETY"}},
                         {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "{"}]}}]},
                         {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "não é json"}]}}]}):
            redator, _ = self.redator([resposta])
            self.assertIsNone(redator.escrever(artigo(1), {}, self.perfil), resposta)

    def test_espera_entre_pedidos(self):
        esperas = []
        redator, _ = self.redator([self.resposta, self.resposta])
        redator._dormir = esperas.append
        redator.escrever(artigo(1), {}, self.perfil)
        redator.escrever(artigo(2), {}, self.perfil)
        self.assertEqual(len(esperas), 1)                            # o primeiro não espera, o segundo sim
        self.assertGreater(esperas[0], g.PAUSA_GEMINI - 1)

    def test_chave_do_gemini_no_ambiente(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "", "GEMINI_API_KEY": "abc", "MODELO_LEGENDA": ""}):
            redator = g.Redator.do_ambiente()
            self.assertIsInstance(redator, g.RedatorGemini)
            self.assertEqual(redator.modelo, g.MODELO_GEMINI)
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "", "GEMINI_API_KEY": "abc", "MODELO_LEGENDA": "gemini-2.5-pro"}):
            self.assertEqual(g.Redator.do_ambiente().modelo, "gemini-2.5-pro")
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "", "GEMINI_API_KEY": "abc", "MODELO_LEGENDA": "claude-opus-5-5"}):
            self.assertEqual(g.Redator.do_ambiente().modelo, g.MODELO_GEMINI)   # modelo de outro fornecedor é ignorado


class Materia(unittest.TestCase):
    def test_extrai_descricao_e_paragrafos(self):
        pagina = """<html><head><meta property="og:description" content="Resumo da matéria &amp; mais.">
        <script>var x = "<p>não é texto da matéria, é script</p>";</script></head><body>
        <nav><p>Menu do site com muitos links que não interessam para a legenda do post</p></nav>
        <article><p>Frank Miller morreu aos 69 anos, segundo a editora, depois de uma longa carreira nos quadrinhos.</p>
        <p>Curto.</p><p>Ele criou Sin City e redefiniu o Batman em O Cavaleiro das Trevas, de 1986, um marco das HQs.
        </article></body></html>"""
        m = g.extrair_materia(pagina)
        self.assertEqual(m["descricao"], "Resumo da matéria & mais.")
        self.assertEqual(len(m["texto"].split("\n\n")), 2)
        self.assertNotIn("script", m["texto"])
        self.assertNotIn("Menu", m["texto"])

    def test_endereco_interno_nao_e_lido(self):
        self.assertEqual(g.ler_materia("http://127.0.0.1/admin"), {})
        self.assertEqual(g.ler_materia("file:///etc/passwd"), {})


class Perfil(unittest.TestCase):
    def ler(self, texto):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "perfil.md").write_text(texto, encoding="utf-8")
            return g.ler_perfil(Path(tmp))

    def test_le_nome_e_arroba_da_release(self):
        p = self.ler("Texto de ajuda.\n\nnome: Página Nova\narroba: paginanova.br\n")
        self.assertEqual((p["nome"], p["arroba"]), ("Página Nova", "@paginanova.br"))

    def test_aceita_markdown_e_maiusculas(self):
        p = self.ler("**Nome:** Outra Página\n**Arroba:** @outra_pagina")
        self.assertEqual((p["nome"], p["arroba"]), ("Outra Página", "@outra_pagina"))

    def test_valor_invalido_fica_com_o_padrao(self):
        p = self.ler("nome: " + "x" * 80 + "\narroba: @@ não vale!")
        self.assertEqual((p["nome"], p["arroba"]), (g.PERFIL_PADRAO["nome"], g.PERFIL_PADRAO["arroba"]))

    def test_modelo_da_release_perfil_e_lido_certo(self):
        p = self.ler((Path(g.AQUI) / "perfil-modelo.md").read_text(encoding="utf-8"))
        self.assertEqual((p["nome"], p["arroba"]), ("Geek em Órbita", "@geekemorbita"))

    def test_sem_pasta_usa_o_padrao(self):
        self.assertEqual(g.ler_perfil(None)["arroba"], "@geekemorbita")

    def test_perfil_da_conta_automatica(self):
        p = g.ler_perfil(None, g.PERFIL_AUTOMATICO_PADRAO)
        self.assertEqual((p["nome"], p["arroba"]), ("Órbita News", "@orbitanewsbr"))
        self.assertTrue(Path(p["logo"]).exists())
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "perfil.md").write_text((Path(g.AQUI) / "perfil-automatico-modelo.md").read_text(encoding="utf-8"), encoding="utf-8")
            p = g.ler_perfil(Path(tmp), g.PERFIL_AUTOMATICO_PADRAO)
            self.assertEqual((p["nome"], p["arroba"]), ("Órbita News", "@orbitanewsbr"))

    def test_legenda_para_outro_perfil_troca_a_hashtag_da_pagina(self):
        auto = g.PERFIL_AUTOMATICO_PADRAO
        legenda = "Texto sobre #geekemorbita no meio.\n\n#marvel #mcu #cinema #filmes #geekemorbita"
        nova = g.legenda_para(legenda, g.PERFIL_PADRAO, auto)
        self.assertTrue(nova.endswith("#filmes #orbitanewsbr"))
        self.assertIn("Texto sobre #geekemorbita no meio.", nova)          # só a última é trocada
        self.assertEqual(g.legenda_para(legenda, g.PERFIL_PADRAO, g.PERFIL_PADRAO), legenda)


class Release(unittest.TestCase):
    itens = [{"id": "radar-1", "aba": "especial", "arquivo": "20261209-x.jpg", "titulo": 'Filme "novo" & mais',
              "banner": 'Filme "novo" & mais', "fonte": "Omelete", "url": "https://exemplo.com/1", "legenda": "Legenda\n\n#geekemorbita"}]

    def test_link_para_a_pagina_das_abas(self):
        self.assertEqual(g.pagina_do_criador("dono/dono.github.io"), "https://dono.github.io/criador/")
        self.assertEqual(g.pagina_do_criador("Dono/projeto"), "https://dono.github.io/projeto/criador/")
        self.assertEqual(g.pagina_do_criador(""), "")

    def test_previa_e_legenda_de_cada_arte(self):
        notas = g.notas_da_release(self.itens, "2026-12-09T10:00:00Z", "dono/dono.github.io")
        url = "https://github.com/dono/dono.github.io/releases/download/artes/20261209-x.jpg"
        self.assertIn(f'<a href="{url}"><img src="{url}"', notas)
        self.assertIn('alt="Filme &quot;novo&quot; &amp; mais"', notas)
        self.assertIn("https://dono.github.io/criador/", notas)
        self.assertIn("## Marvel, DC e Harry Potter", notas)
        self.assertIn("```text", notas)

    def test_texto_da_release_nao_passa_do_limite(self):
        muitos = [dict(self.itens[0], id=f"radar-{i}", legenda="x" * 3000) for i in range(30)]
        notas = g.notas_da_release(muitos, "2026-12-09T10:00:00Z", "dono/repo", max_chars=20_000)
        self.assertLess(len(notas), 21_000)
        self.assertIn("Mais artes na página das abas", notas)


class Titulo(unittest.TestCase):
    medir = staticmethod(lambda t: len(t) * 10.0)

    def test_evita_palavra_sozinha_na_ultima_linha(self):
        linhas = g.quebrar_bonito("A AMEAÇA EM CADA FILME DOS VINGADORES", 330, self.medir)
        self.assertGreater(len(linhas[-1].split()), 1, linhas)

    def test_evita_linha_terminando_em_preposicao(self):
        linhas = g.quebrar_bonito("FRANK MILLER AUTOR DE BATMAN MORRE AOS SESSENTA ANOS", 240, self.medir)
        for linha in linhas[:-1]:
            self.assertNotIn(linha.split()[-1], g.CURTAS, linhas)

    def test_slug(self):
        self.assertEqual(g.slug("Vingadores: Doutor Destino é o maior!"), "vingadores-doutor-destino-e-o-maior")


@unittest.skipUnless(TEM_PILLOW, "precisa do Pillow e da fonte Inter")
class Desenho(unittest.TestCase):
    def foto(self, w=1600, h=900, cor=(30, 90, 160)):
        return Image.new("RGB", (w, h), cor)

    def test_arte_no_tamanho_do_feed_com_faixa_branca(self):
        im = g.arte("Novo filme dos Simpsons zoa os Vingadores", self.foto())
        self.assertEqual(im.size, (1080, 1350))
        self.assertEqual(im.getpixel((1000, 20)), (255, 255, 255))      # faixa branca no topo
        self.assertEqual(im.getpixel((540, 1000)), (30, 90, 160))       # foto embaixo

    def test_titulo_longo_diminui_a_letra_e_cabe(self):
        L = g.layout_titulo("Frank Miller, autor de Batman: O Cavaleiro das Trevas, Sin City e 300, morre aos 69 anos")
        self.assertLessEqual(L["tamanho"], 56)
        self.assertLessEqual(L["faixa"], 1350 * 0.40 + 1)

    def test_perfil_com_logo_nao_quadrado_e_nome_comprido(self):
        with tempfile.TemporaryDirectory() as tmp:
            logo = Path(tmp) / "logo"
            Image.new("RGB", (400, 200), (200, 30, 30)).save(logo, "PNG")
            (Path(tmp) / "perfil.md").write_text("nome: Um Nome de Página Bem Comprido Mesmo\narroba: @pagina", encoding="utf-8")
            perfil = g.ler_perfil(Path(tmp))
            self.assertEqual(perfil["logo"], str(logo))
            im = g.arte("Título", self.foto(), perfil)
            self.assertEqual(im.size, (1080, 1350))
            r, gg, _ = im.getpixel((48 + 58, 48 + 58))                  # centro do avatar: o logo vermelho
            self.assertGreater(r, 150)
            self.assertLess(gg, 90)

    def test_paginas_parceiras_da_lista(self):
        with tempfile.TemporaryDirectory() as tmp:
            Image.new("RGB", (300, 300), (10, 200, 10)).save(Path(tmp) / "logo-ana.png")
            Image.new("RGB", (300, 300), (200, 10, 10)).save(Path(tmp) / "logo-bia.png")
            (Path(tmp) / "quebrado.png").write_bytes(b"nao e imagem")
            lista = Path(tmp) / "perfis-extras.json"
            lista.write_text(json.dumps({"perfis": [
                {"id": "ana", "nome": "Ana Geek", "arroba": "@ana.geek", "logo": "logo-ana.png"},
                {"id": "bia", "nome": "Bia Nerd", "arroba": "bianerd", "logo": "../logo-bia.png"},   # só o nome do arquivo vale
                {"id": "ana", "nome": "Repetida", "arroba": "@x", "logo": "logo-ana.png"},
                {"id": "auto", "nome": "Reservado", "arroba": "@x", "logo": "logo-ana.png"},
                {"id": "Com Espaco", "nome": "Id ruim", "arroba": "@x", "logo": "logo-ana.png"},
                {"id": "sem", "nome": "Sem logo", "arroba": "@x", "logo": "quebrado.png"},
                {"id": "arroba", "nome": "Arroba ruim", "arroba": "@não vale", "logo": "logo-ana.png"},
            ]}), encoding="utf-8")
            extras = g.ler_extras(lista)
            self.assertEqual([(p["id"], p["nome"], p["arroba"]) for p in extras],
                             [("ana", "Ana Geek", "@ana.geek"), ("bia", "Bia Nerd", "@bianerd")])
            self.assertEqual(extras[1]["logo"], str(Path(tmp) / "logo-bia.png"))
            self.assertEqual(g.tag_da_pagina(extras[0]), "#anageek")
            # a release perfil-<id> troca nome e @ depois
            (Path(tmp) / "perfil-ana").mkdir()
            (Path(tmp) / "perfil-ana" / "perfil.md").write_text("nome: Ana Nova\narroba: @ananova", encoding="utf-8")
            extras = g.ler_extras(lista, Path(tmp))
            self.assertEqual((extras[0]["nome"], extras[0]["arroba"], extras[0]["id"]), ("Ana Nova", "@ananova", "ana"))

    def test_lista_de_paginas_parceiras_ausente_ou_quebrada(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(g.ler_extras(Path(tmp) / "nao-existe.json"), [])
            (Path(tmp) / "ruim.json").write_text("{nao e json", encoding="utf-8")
            self.assertEqual(g.ler_extras(Path(tmp) / "ruim.json"), [])
        self.assertEqual(g.ler_extras(None), [])

    def test_lista_do_repositorio_e_valida(self):
        dados = json.loads(g.PERFIS_EXTRAS.read_text(encoding="utf-8"))
        extras = g.ler_extras()
        self.assertEqual(len(extras), len(dados["perfis"]))              # nenhuma ficou de fora
        for p in extras:
            self.assertTrue((g.AQUI / Path(p["logo"]).name).exists())
            self.assertNotIn(p["id"], g.IDS_RESERVADOS)

    def test_logo_quebrado_fica_com_o_padrao(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "logo").write_bytes(b"isto nao e imagem")
            self.assertEqual(g.ler_perfil(Path(tmp))["logo"], g.PERFIL_PADRAO["logo"])

    def test_foto_base_cobre_a_maior_area_sem_cortar(self):
        for w, h in [(1600, 900), (800, 1600), (300, 300)]:
            base = g.foto_base(self.foto(w, h))
            self.assertGreaterEqual(base.width, 1080 - 1)
            self.assertGreaterEqual(base.height, g.ALTURA_FOTO_BASE - 1)
            self.assertAlmostEqual(base.width / base.height, w / h, places=2)

    def rodar(self, tmp, artigos, agora, baixar=None, **extra):
        news = Path(tmp) / "news.json"
        news.write_text(json.dumps({"updatedAt": agora.isoformat(), "articles": artigos}), encoding="utf-8")
        return g.gerar(news, Path(tmp) / f"saida-{agora:%d%H}", Path(tmp) / "dados" / "artes.json", repo="dono/dono.github.io",
                       baixar=baixar or (lambda url: self.foto(800, 1000)), ler=None, agora=agora, **extra)

    def test_artes_se_acumulam_entre_rodadas(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        t1 = t0 + dt.timedelta(hours=2)
        with tempfile.TemporaryDirectory() as tmp:
            r1 = self.rodar(tmp, [artigo(1), artigo(2)], t0)
            r2 = self.rodar(tmp, [artigo(2), artigo(3), artigo(4)], t1)
            self.assertEqual(len(r1["novos"]), 2)
            self.assertEqual({i["id"] for i in r2["novos"]}, {artigo(3)["id"], artigo(4)["id"]})   # a 2 não é refeita
            self.assertEqual(len(r2["itens"]), 4)                        # a rodada nova não apagou as de antes
            self.assertEqual(len((Path(tmp) / f"saida-{t1:%d%H}" / "manter.txt").read_text().split()), 5)  # 4 artes + legendas.txt
            dados = json.loads((Path(tmp) / "dados" / "artes.json").read_text(encoding="utf-8"))
            self.assertEqual(len(dados["itens"]), 4)
            self.assertEqual(dados["perfil"]["arroba"], "@geekemorbita")
            for item in dados["itens"]:
                self.assertTrue((Path(tmp) / "dados" / item["foto"]).exists())
                self.assertIn(item["aba"], g.ABAS)
                self.assertEqual(len(re.findall(r"#\w+", item["legenda"])), 5)
            self.assertTrue((Path(tmp) / "dados" / "logo.png").exists())

    def test_artes_velhas_saem_depois_dos_dias_guardados(self):
        t0 = dt.datetime(2026, 12, 1, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            self.rodar(tmp, [artigo(1)], t0)
            r = self.rodar(tmp, [artigo(2)], t0 + dt.timedelta(days=g.DIAS_GUARDADOS, hours=1))
            self.assertEqual([i["id"] for i in r["itens"]], [artigo(2)["id"]])
            self.assertEqual(len(list((Path(tmp) / "dados" / "fotos").glob("*.jpg"))), 1)

    def test_historico_nao_passa_do_teto_de_arquivos_por_release(self):
        # dez/2026: ~170 artes por dia em 7 dias passaram de 1000, o limite do GitHub por release, e o
        # upload falhava. O histórico fica com as mais novas, e o que foi desenhado para as que saíram
        # nesta rodada não sobe.
        self.assertLess(g.MAX_ARTES_GUARDADAS + 1, 1000)                 # + legendas.txt
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        t1 = t0 + dt.timedelta(hours=2)
        extras = [{"id": "amigos", "nome": "Amigos", "arroba": "@amigos", "logo": g.PERFIL_PADRAO["logo"], "logoRepo": ""}]
        with tempfile.TemporaryDirectory() as tmp:
            self.rodar(tmp, [artigo(1), artigo(2)], t0, max_artes=3)
            r = self.rodar(tmp, [artigo(3), artigo(4)], t1, max_artes=3, extras=extras)
            self.assertEqual(len(r["itens"]), 3)
            self.assertEqual({i["criadoEm"] for i in r["itens"][:2]}, {g._iso(t1)})   # as novas ficam
            saida = Path(tmp) / f"saida-{t1:%d%H}"
            manter = set((saida / "manter.txt").read_text().split())
            self.assertEqual(manter, {i["arquivo"] for i in r["itens"]} | {"legendas.txt"})
            sobe = {p.name for p in (saida / "novas").glob("*.jpg")}
            self.assertLessEqual(sobe, manter)
            for pasta, lista in (("novas-auto", "manter-auto.txt"), ("novas-amigos", "manter-amigos.txt")):
                self.assertLessEqual({p.name for p in (saida / pasta).glob("*.jpg")}, set((saida / lista).read_text().split()))
            dados = json.loads((Path(tmp) / "dados" / "artes.json").read_text(encoding="utf-8"))
            self.assertEqual(len(dados["itens"]), 3)
            self.assertEqual(len(list((Path(tmp) / "dados" / "fotos").glob("*.jpg"))), 3)

    def test_workflow_limpa_a_release_antes_de_subir_as_artes_novas(self):
        wf = (g.AQUI.parent / ".github" / "workflows" / "artes-instagram.yml").read_text(encoding="utf-8")
        passo = wf[wf.index("- name: Publicar"):wf.index("- name: Postar na conta automática")]
        self.assertLess(passo.index("limpar artes saida/manter.txt"), passo.index("gh release upload artes "))
        self.assertLess(passo.index("limpar artes-auto"), passo.index("gh release upload artes-auto"))
        self.assertLess(passo.index('limpar "artes-$id"'), passo.index('gh release upload "artes-$id"'))

    def test_foto_que_falha_tenta_de_novo_e_depois_desiste(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        chamadas = []

        def baixar(url):
            chamadas.append(url)
            raise OSError("fora do ar")
        with tempfile.TemporaryDirectory() as tmp:
            for h in range(g.TENTATIVAS_FOTO + 2):
                r = self.rodar(tmp, [artigo(1)], t0 + dt.timedelta(hours=h), baixar=baixar)
                self.assertEqual(r["itens"], [])
            self.assertEqual(len(chamadas), g.TENTATIVAS_FOTO)

    def test_legenda_da_ia_e_sugestoes_de_banner_vao_para_o_historico(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            r = self.rodar(tmp, [artigo(1, title="Morre Frank Miller aos 69 anos")], t0, redator=g.Redator(FakeIA()))
            item = r["itens"][0]
            self.assertTrue(item["ia"])
            self.assertEqual(item["banner"], "Frank Miller, criador de Sin City, morre aos 69 anos")
            self.assertEqual(item["sugestoes"][0], "Morre Frank Miller aos 69 anos")   # a manchete fica como opção
            self.assertIn("Adeus, Frank Miller", item["sugestoes"])

    def test_sobra_de_ia_refaz_legendas_recentes_sem_mudar_o_banner(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            self.rodar(tmp, [artigo(1, title="Morre Frank Miller aos 69 anos", tags=["luto"])], t0 - dt.timedelta(hours=60))
            self.rodar(tmp, [artigo(2, title="Batman ganha trailer")], t0 - dt.timedelta(hours=2))
            antes = {i["id"]: i for i in json.loads((Path(tmp) / "dados" / "artes.json").read_text(encoding="utf-8"))["itens"]}
            fake = FakeIA()
            r = self.rodar(tmp, [], t0, redator=g.Redator(fake))
            depois = {i["id"]: i for i in r["itens"]}
            recente, velha = depois[artigo(2)["id"]], depois[artigo(1)["id"]]
            self.assertTrue(recente["ia"])
            self.assertNotEqual(recente["legenda"], antes[artigo(2)["id"]]["legenda"])
            self.assertEqual(recente["banner"], antes[artigo(2)["id"]]["banner"])       # a arte já desenhada não muda
            self.assertEqual(recente["sugestoes"][0], "Frank Miller, criador de Sin City, morre aos 69 anos")
            self.assertFalse(velha["ia"])                                               # mais de 48 h: fica como está
            self.assertEqual(len(fake.pedidos), 1)
            self.assertIn("Batman ganha trailer", fake.pedidos[0]["messages"][0]["content"])

    def test_cada_arte_sai_tambem_com_o_perfil_da_conta_automatica(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            r = self.rodar(tmp, [artigo(1), artigo(2)], t0)
            saida = Path(tmp) / f"saida-{t0:%d%H}"
            for item in r["itens"]:
                self.assertEqual(item["arquivoAuto"], item["arquivo"][:-4] + "-auto.jpg")
                principal = Image.open(saida / "novas" / item["arquivo"])
                auto = Image.open(saida / "novas-auto" / item["arquivoAuto"])
                self.assertEqual(auto.size, (1080, 1350))
                self.assertNotEqual(principal.crop((48, 48, 164, 164)).tobytes(), auto.crop((48, 48, 164, 164)).tobytes())  # outro logo
            manter_auto = (saida / "manter-auto.txt").read_text().split()
            self.assertEqual(sorted(manter_auto), sorted(i["arquivoAuto"] for i in r["itens"]))
            dados = json.loads((Path(tmp) / "dados" / "artes.json").read_text(encoding="utf-8"))
            self.assertEqual(dados["perfis"]["auto"]["arroba"], "@orbitanewsbr")
            self.assertEqual(dados["perfis"]["auto"]["hashtag"], "#orbitanewsbr")
            self.assertEqual(dados["perfis"]["principal"]["hashtag"], "#geekemorbita")
            self.assertTrue((Path(tmp) / "dados" / "logo-auto.png").exists())

    def test_artes_antigas_ganham_a_versao_da_conta_automatica(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            self.rodar(tmp, [artigo(1)], t0)
            caminho = Path(tmp) / "dados" / "artes.json"
            dados = json.loads(caminho.read_text(encoding="utf-8"))
            for item in dados["itens"]:
                item.pop("arquivoAuto")                                  # como as artes de antes desta mudança
            caminho.write_text(json.dumps(dados), encoding="utf-8")
            t1 = t0 + dt.timedelta(hours=2)
            r = self.rodar(tmp, [artigo(1)], t1)
            self.assertEqual(r["novos"], [])
            item = r["itens"][0]
            self.assertEqual(item["arquivoAuto"], item["arquivo"][:-4] + "-auto.jpg")
            self.assertTrue((Path(tmp) / f"saida-{t1:%d%H}" / "novas-auto" / item["arquivoAuto"]).exists())

    def extras(self, tmp, *ids):
        lista = Path(tmp) / "extras" / "perfis-extras.json"
        lista.parent.mkdir(exist_ok=True)
        cores = [(10, 200, 10), (200, 10, 200), (240, 200, 0)]
        for i, pid in enumerate(ids):
            Image.new("RGB", (300, 300), cores[i % 3]).save(lista.parent / f"logo-{pid}.png")
        lista.write_text(json.dumps({"perfis": [{"id": pid, "nome": f"Página {pid}", "arroba": f"@{pid}",
                                                 "logo": f"logo-{pid}.png"} for pid in ids]}), encoding="utf-8")
        return g.ler_extras(lista)

    def test_cada_arte_sai_tambem_com_as_paginas_parceiras(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            r = self.rodar(tmp, [artigo(1), artigo(2)], t0, extras=self.extras(tmp, "ana", "bia"))
            saida = Path(tmp) / f"saida-{t0:%d%H}"
            for item in r["itens"]:
                self.assertEqual(item["versoes"], {"ana": item["arquivo"][:-4] + "-ana.jpg", "bia": item["arquivo"][:-4] + "-bia.jpg"})
                auto = Image.open(saida / "novas-auto" / item["arquivoAuto"])
                ana = Image.open(saida / "novas-ana" / item["versoes"]["ana"])
                self.assertEqual(ana.size, (1080, 1350))
                r_, g_, b_ = ana.getpixel((48 + 58, 48 + 58))              # o logo verde da página parceira
                self.assertGreater(g_, 150)
                self.assertLess(r_, 90)
                self.assertNotEqual(auto.crop((48, 48, 164, 164)).tobytes(), ana.crop((48, 48, 164, 164)).tobytes())
                self.assertTrue((saida / "novas-bia" / item["versoes"]["bia"]).exists())
                self.assertEqual(item["arquivoAuto"], item["arquivo"][:-4] + "-auto.jpg")   # a conta automática continua igual
            self.assertEqual(sorted((saida / "manter-ana.txt").read_text().split()), sorted(i["versoes"]["ana"] for i in r["itens"]))
            dados = json.loads((Path(tmp) / "dados" / "artes.json").read_text(encoding="utf-8"))
            self.assertEqual(list(dados["perfis"]), ["principal", "auto", "ana", "bia"])
            ana = dados["perfis"]["ana"]
            self.assertEqual((ana["nome"], ana["arroba"], ana["hashtag"], ana["release"], ana["versao"], ana["logo"]),
                             ("Página ana", "@ana", "#ana", "artes-ana", "ana", "logo-ana.png"))
            self.assertTrue(ana["parceira"])
            self.assertTrue((Path(tmp) / "dados" / "logo-ana.png").exists())

    def test_artes_antigas_ganham_a_versao_da_pagina_parceira_aos_poucos(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            self.rodar(tmp, [artigo(1), artigo(2), artigo(3)], t0)               # antes da página parceira
            extras = self.extras(tmp, "ana")
            t1 = t0 + dt.timedelta(hours=2)
            r = self.rodar(tmp, [], t1, extras=extras, max_antigas=2)
            self.assertEqual(sum(1 for i in r["itens"] if "ana" in i["versoes"]), 2)
            self.assertEqual(len(list((Path(tmp) / f"saida-{t1:%d%H}" / "novas-ana").glob("*.jpg"))), 2)
            t2 = t1 + dt.timedelta(hours=2)
            r = self.rodar(tmp, [], t2, extras=extras, max_antigas=2)
            self.assertTrue(all("ana" in i["versoes"] for i in r["itens"]))      # a que faltava saiu na rodada seguinte
            self.assertEqual(len(list((Path(tmp) / f"saida-{t2:%d%H}" / "novas-ana").glob("*.jpg"))), 1)

    def test_pagina_parceira_que_sai_da_lista_some_do_historico(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            self.rodar(tmp, [artigo(1)], t0, extras=self.extras(tmp, "ana"))
            r = self.rodar(tmp, [artigo(2)], t0 + dt.timedelta(hours=2))
            self.assertTrue(all(i["versoes"] == {} for i in r["itens"]))
            dados = json.loads((Path(tmp) / "dados" / "artes.json").read_text(encoding="utf-8"))
            self.assertEqual(list(dados["perfis"]), ["principal", "auto"])
            self.assertFalse((Path(tmp) / "dados" / "logo-ana.png").exists())
            self.assertTrue((Path(tmp) / "dados" / "logo-auto.png").exists())

    def test_aba_dc_guarda_as_franquias_de_cada_arte(self):
        t0 = dt.datetime(2026, 12, 10, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            r = self.rodar(tmp, [artigo(1, title="Esquadrão Suicida ganha nova série na HBO"), artigo(2)], t0)
            por_id = {i["id"]: i for i in r["itens"]}
            self.assertEqual(por_id[artigo(1)["id"]]["franquias"], ["dc"])
            self.assertEqual(por_id[artigo(1)["id"]]["aba"], "especial")
            self.assertIn("DC", por_id[artigo(1)["id"]]["selos"])
            self.assertEqual(por_id[artigo(2)["id"]]["franquias"], [])
            dados = json.loads((Path(tmp) / "dados" / "artes.json").read_text(encoding="utf-8"))
            self.assertEqual(dados["abas"]["dc"], "DC")
            self.assertEqual(dados["abas"]["marvel"], "Marvel")

    def test_aba_marvel_guarda_a_franquia(self):
        t0 = dt.datetime(2026, 12, 10, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            r = self.rodar(tmp, [artigo(1, title="Yelena Belova lidera os Novos Vingadores")], t0)
            self.assertEqual(r["itens"][0]["franquias"], ["marvel"])
        velha = {"titulo": "Thanos pode voltar", "selos": [], "aba": "outras"}
        g.atualizar_franquias(velha)
        self.assertEqual((velha["franquias"], velha["aba"]), (["marvel"], "especial"))

    def test_artes_antigas_ganham_as_franquias_sem_perder_nenhuma(self):
        velha_dc = {"titulo": "Novo trailer chega hoje", "selos": ["DC", "Luto"], "aba": "especial"}   # sem "franquias"
        g.atualizar_franquias(velha_dc)
        self.assertEqual(velha_dc["franquias"], ["dc"])
        nova_dc = {"titulo": "Amanda Waller volta em nova temporada", "selos": [], "aba": "outras"}     # a lista cresceu
        g.atualizar_franquias(nova_dc)
        self.assertEqual((nova_dc["franquias"], nova_dc["selos"], nova_dc["aba"]), (["dc"], ["DC"], "especial"))
        marvel = {"titulo": "Trailer novo chega hoje", "franquias": ["marvel"], "selos": ["Marvel"], "aba": "especial"}
        g.atualizar_franquias(marvel)
        self.assertEqual(marvel["franquias"], ["marvel"])                 # o título não fala de Marvel, mas não perde
        outra = {"titulo": "Mario Kart ganha atualização", "selos": [], "aba": "outras"}
        g.atualizar_franquias(outra)
        self.assertEqual((outra["franquias"], outra["aba"]), ([], "outras"))

    def test_sem_ia_o_banner_e_a_manchete_limpa(self):
        t0 = dt.datetime(2026, 12, 9, 10, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            r = self.rodar(tmp, [artigo(1, title="Batman | Filme ganha trailer; Confira!")], t0)
            self.assertEqual(r["itens"][0]["banner"], "Batman: Filme ganha trailer")
            self.assertFalse(r["itens"][0]["ia"])


if __name__ == "__main__":
    unittest.main()
