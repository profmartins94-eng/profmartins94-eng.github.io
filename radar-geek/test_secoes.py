"""Seções de luto, análises, eventos e direção, sem acesso à rede."""
import datetime as dt
import unittest
from unittest.mock import patch

import radar_geek as radar


def analisar(titulo, **fonte):
    n = radar.Noticia(titulo=titulo, link="https://example.com/n", resumo="", data=None,
                      fonte="Teste", pais=fonte.pop("pais", "INT"))
    fonte.setdefault("nome", "Teste")
    return n if radar.analisar(n, fonte) else None


class LutoTests(unittest.TestCase):
    def test_falecimentos_reais(self):
        for titulo in ("Voice Actor Eric Bauza Memorialized by Friends & Animation Community",
                       "'Star Wars' Actor John Doe Dies at 82",
                       "Seiyuu Jane Doe Passed Away",
                       "Dublador de Goku faleceu aos 80 anos",
                       "Morre o ator que viveu o Coringa nos anos 80",
                       "Mangaka de clássico shonen morreu aos 70 anos"):
            with self.subTest(titulo=titulo):
                n = analisar(titulo, filtrar=True)
                self.assertIsNotNone(n, "deveria passar no filtro geek")
                self.assertTrue(n.luto)
                self.assertFalse(n.escalacao)
                self.assertEqual(radar.secao_da(n), "luto")

    def test_mortes_de_personagem_nao_sao_luto(self):
        for titulo in ("Superman Dies in Absolute Superman #12",
                       "Every Character Who Dies in The Boys Season 5",
                       "Death Stranding 2 ganha nova atualização",
                       "A morte do personagem em One Piece explicada: teoria",
                       "Star Wars Outlaws Online Mode Dies Next Month",
                       "Evil Dead Director Returns for New Sequel",
                       "Batman Actor Aged 70 Returns to the Role"):
            with self.subTest(titulo=titulo):
                n = analisar(titulo)
                self.assertFalse(n.luto)


class ProblemasDaPrimeiraRodadaReal(unittest.TestCase):
    """Casos tirados da rodada de teste com as fontes reais (out/2026)."""

    def test_luto_com_personagens_homenagens_e_causa_da_morte(self):
        for titulo in ("Morre o dublador que deu voz a personagens como Pernalonga e Patolino, Eric Bauza, aos 46 anos",
                       "Star Trek and Ferris Bueller Actor Richard Riehle's Cause of Death Revealed",
                       "Wildwood Debuts; Remembering Eric Bauza",
                       "Animation Community Pays Tribute to Voice Actor Eric Bauza"):
            with self.subTest(titulo=titulo):
                self.assertTrue(analisar(titulo, pais="BR").luto)

    def test_dc_de_cargo_publico_e_acdc_nao_sao_geek(self):
        for titulo in ("DC Kulgam reviews drug control measures in NCORD meeting",
                       "DC Udhampur reviews status of telecom services"):
            with self.subTest(titulo=titulo):
                self.assertIsNone(analisar(titulo, filtrar=True, gnews="review"))
        self.assertIsNone(analisar("Classic DVD Reviews: AC/DC Back in Black", filtrar=True))
        self.assertIsNotNone(analisar("DC Officially Debuts an Unbelievable Redesign for Classic Hero", filtrar=True))

    def test_state_of_play_comum_nao_e_evento(self):
        self.assertIsNone(analisar("Bret Baier breaks down the state of play in the latest Power Rankings", filtrar=True))

    def test_mesma_morte_em_varios_sites_vira_uma_so(self):
        agora = dt.datetime(2026, 10, 28, tzinfo=dt.timezone.utc)
        titulos = ["Eric Bauza, Looney Tunes Voice Actor, Dies at 46",
                   "Emmy-winning voice actor Eric Bauza, known for Bugs Bunny, dies at 46",
                   "Walter Koenig, Star Trek's Chekov, Dies at 90",
                   "Star Trek Actor Richard Riehle Dies at 77"]
        noticias = []
        for i, titulo in enumerate(titulos):
            n = radar.Noticia(titulo=titulo, link=f"https://example.com/{i}", resumo="", data=agora, fonte=f"F{i}", pais="INT")
            self.assertTrue(radar.analisar(n, {"nome": "t"}))
            noticias.append(n)
        juntas = radar.juntar_repetidas(noticias)
        self.assertEqual(len(juntas), 3)  # as duas do Eric Bauza juntas; Koenig e Riehle separados

    def test_posts_de_redes_sociais_do_google_ficam_de_fora(self):
        rss = (b'<rss><channel><item><title>Ator de Star Trek morre - Facebook</title>'
               b'<link>https://news.google.com/rss/articles/CBMiAAAAAAAAAAAAAAAAAAAA</link>'
               b'<pubDate>Tue, 27 Oct 2026 10:00:00 GMT</pubDate><source url="https://facebook.com">Facebook</source></item>'
               b'<item><title>Ator de Star Trek morre - Omelete</title>'
               b'<link>https://news.google.com/rss/articles/CBMiBBBBBBBBBBBBBBBBBBBB</link>'
               b'<pubDate>Tue, 27 Oct 2026 10:00:00 GMT</pubDate><source url="https://omelete.com.br">Omelete</source></item>'
               b'</channel></rss>')
        with patch.object(radar, "baixar", return_value=rss):
            _, noticias, erro = radar.buscar_fonte({"nome": "Google", "gnews": "x", "idioma": "pt", "pais": "BR"}, 1)
        self.assertEqual(erro, "")
        self.assertEqual([n.fonte for n in noticias], ["Omelete"])

    def test_releases_de_empresa_do_google_ficam_de_fora(self):
        itens = b"".join(
            b'<item><title>Marca leva cosplay para a L.A. Comic Con 2026 - ' + nome + b'</title>'
            b'<link>https://news.google.com/rss/articles/CBMi' + nome.replace(b" ", b"") + b'</link>'
            b'<pubDate>Tue, 27 Oct 2026 10:00:00 GMT</pubDate><source url="https://example.com">' + nome + b'</source></item>'
            for nome in (b"PRWeb", b"PR Newswire", b"Business Wire", b"GlobeNewswire", b"Omelete"))
        with patch.object(radar, "baixar", return_value=b"<rss><channel>" + itens + b"</channel></rss>"):
            _, noticias, _ = radar.buscar_fonte({"nome": "Google", "gnews": "x", "idioma": "pt", "pais": "BR"}, 1)
        self.assertEqual([n.fonte for n in noticias], ["Omelete"])


class EventoTests(unittest.TestCase):
    def test_evento_e_hashtag(self):
        casos = [("CCXP 2026: Marvel confirma painel com elenco de Doomsday", "ccxp", "#CCXP"),
                 ("Anime Friends anuncia convidados japoneses", "anime friends", "#AnimeFriends"),
                 ("Everything Announced at the Nintendo Direct", "nintendo direct", "#NintendoDirect")]
        for titulo, evento, tag in casos:
            with self.subTest(titulo=titulo):
                n = analisar(titulo, pais="BR")
                self.assertEqual(n.evento, evento)
                self.assertIn(tag, radar.hashtags(n))
                self.assertIn("🎪 Evento", radar.selos(n))


class AnaliseTests(unittest.TestCase):
    def test_criticas_e_primeiras_reacoes(self):
        for titulo in ("Avengers: Doomsday First Reactions Call It the Biggest MCU Movie Yet",
                       "Supergirl Review: DC Studios Delivers",
                       "Crítica: Superman acerta no tom e diverte",
                       "Rotten Tomatoes score revealed for The Batman Part II"):
            with self.subTest(titulo=titulo):
                n = analisar(titulo, filtrar=True)
                self.assertTrue(n.analise)
                self.assertEqual(radar.secao_da(n), "analises")

    def test_fonte_de_critica_marca_tudo_como_analise(self):
        self.assertTrue(analisar("Batman ganha novo trailer", analise=True).analise)


class DirecaoTests(unittest.TestCase):
    def test_diretores_entram_em_escalacoes(self):
        for titulo in ("Denis Villeneuve Set to Direct New Batman Film",
                       "Marvel Taps Jane Doe to Direct Blade",
                       "Fulano vai dirigir o novo filme do Homem-Aranha"):
            with self.subTest(titulo=titulo):
                n = analisar(titulo, filtrar=True)
                self.assertTrue(n.escalacao)
                self.assertEqual(radar.secao_da(n), "escalacoes")


class GtaEStarWarsTests(unittest.TestCase):
    """O dono pediu que GTA 6 e Star Wars apareçam sempre no radar (dez/2026)."""

    def test_buscas_proprias_no_brasil_e_la_fora(self):
        for termo in ("GTA 6", "Star Wars"):
            paises = {f["pais"] for f in radar.FONTES if f.get("gnews", "").startswith(f'"{termo}"') and not f.get("meme")}
            self.assertEqual(paises, {"BR", "INT"}, termo)

    def test_pop_collider_esta_nas_fontes(self):
        fonte = next(f for f in radar.FONTES if f["nome"] == "Pop Collider")
        self.assertEqual((fonte["gnews"], fonte["pais"], fonte["filtrar"]), ("site:popcollider.com.br", "BR", True))

    def test_manchetes_das_buscas_passam_no_filtro(self):
        casos = {"GTA 6 ganha novo trailer e data de lançamento": "games", "Rockstar mostra GTA VI rodando no PS5": "games",
                 "Star Wars: novo filme de Rey ganha diretor": "pop", "The Mandalorian and Grogu ganha pôster final": "pop",
                 "Darth Vader volta em nova série": "pop"}
        for titulo, categoria in casos.items():
            n = analisar(titulo, pais="BR", filtrar=True, gnews="x")
            self.assertIsNotNone(n, titulo)
            self.assertIn(categoria, n.categorias, titulo)


class DcTests(unittest.TestCase):
    """O dono quer tudo da DC no radar e na aba DC do criador (dez/2026)."""

    def test_buscas_so_da_dc_no_brasil_e_la_fora_sem_dc_sozinho(self):
        buscas = [f for f in radar.FONTES if f.get("gnews", "").startswith('"DC Studios" OR DCU OR "DC Comics"')]
        self.assertEqual({f["pais"] for f in buscas}, {"BR", "INT"})
        for f in buscas:
            self.assertTrue(f["filtrar"])
            self.assertNotRegex(f["gnews"], r'(^|\s)DC(\s|$)')          # "DC" sozinho pega cargo público na Índia

    def test_nenhuma_busca_do_google_usa_dc_sozinho(self):
        for f in radar.FONTES:
            if f.get("gnews") and not f["gnews"].startswith("site:"):
                self.assertNotRegex(f["gnews"].replace('"DC Studios"', "").replace('"DC Comics"', ""), r'(^|\s)DC(\s|$)', f["gnews"])

    def test_diretores_troca_de_elenco_e_o_pessoal_antigo_da_dc(self):
        buscas = " | ".join(f.get("gnews", "") for f in radar.FONTES)
        for termo in ('"James Gunn"', '"Matt Reeves"', "recast", '"Henry Cavill"', '"Zack Snyder"', "substituído"):
            self.assertIn(termo, buscas)
        tags_dc = [f for f in radar.FONTES if f.get("tema") == "dc"]
        self.assertGreaterEqual(len(tags_dc), 3)                         # a parte da DC dos grandes sites
        self.assertGreater(radar.LIMITE_POR_SECAO["dc"], 15)

    def test_herois_viloes_e_elenco_da_dc_viram_dc(self):
        for titulo in ("Esquadrão Suicida ganha nova série", "Amanda Waller volta em nova temporada",
                       "David Corenswet treina para Homem do Amanhã", "Ra's al Ghul aparece em nova HQ",
                       "Smallville ganha reboot animado", "Poison Ivy ganha série solo", "Hal Jordan e John Stewart em Lanterns",
                       "Mutano e Estelar no novo Jovens Titãs", "Adão Negro 2 é cancelado"):
            n = analisar(titulo, pais="BR", filtrar=True, gnews="x")
            self.assertTrue(n and "dc" in n.categorias, titulo)

    def test_palavras_comuns_nao_viram_dc(self):
        for titulo in ("Filme bizarro estreia na Netflix", "Lobo-guará é visto em parque", "O espantalho da fazenda"):
            n = analisar(titulo, pais="BR", filtrar=True, gnews="x")
            self.assertTrue(n is None or "dc" not in n.categorias, titulo)


class MarvelTests(unittest.TestCase):
    """O dono quer a Marvel tão completa quanto a DC (dez/2026)."""

    def test_buscas_diretores_troca_de_elenco_e_elenco_antigo(self):
        buscas = " | ".join(f.get("gnews", "") for f in radar.FONTES)
        for termo in ('"Kevin Feige"', '"Russo brothers"', '"irmãos Russo"', '"Robert Downey Jr"', '"Chris Evans"',
                      'recast OR recasting OR replaced OR exits OR "drops out" Marvel'):
            self.assertIn(termo, buscas)
        gerais = [f for f in radar.FONTES if f.get("gnews", "").startswith('"Marvel Studios" OR MCU')]
        self.assertEqual({f["pais"] for f in gerais}, {"BR", "INT"})
        self.assertGreaterEqual(len([f for f in radar.FONTES if f.get("tema") == "marvel"]), 3)
        self.assertEqual(radar.LIMITE_POR_SECAO["marvel"], radar.LIMITE_POR_SECAO["dc"])

    def test_herois_viloes_e_bastidores_da_marvel_viram_marvel(self):
        for titulo in ("Thanos pode voltar em Guerras Secretas", "Yelena Belova lidera os Novos Vingadores",
                       "Matt Murdock e Wilson Fisk se enfrentam de novo", "Miles Morales ganha filme live-action",
                       "Kevin Feige fala do futuro do MCU", "Irmãos Russo revelam bastidores", "Reed Richards e Sue Storm em nova foto"):
            n = analisar(titulo, pais="BR", filtrar=True, gnews="x")
            self.assertTrue(n and "marvel" in n.categorias, titulo)

    def test_palavras_comuns_nao_viram_marvel(self):
        for titulo in ("Polícia prende kingpin do tráfico", "Um novo dia para o cinema nacional", "Juggernaut do futebol vence de novo",
                       "Taskmaster ganha nova temporada na TV britânica", "Agente americano é preso"):
            n = analisar(titulo, pais="BR", filtrar=True, gnews="x")
            self.assertTrue(n is None or "marvel" not in n.categorias, titulo)


class GoogleNoticiasSemRajadaTests(unittest.TestCase):
    def erro(self, codigo):
        import urllib.error
        return urllib.error.HTTPError("https://news.google.com/rss/search?q=x", codigo, "x", {}, None)

    def test_tenta_de_novo_depois_do_429(self):
        url = radar.url_google_news("Batman", "en", 1)
        with patch.object(radar, "_baixar", side_effect=[self.erro(429), b"<rss/>"]) as baixar, \
                patch.object(radar.time, "sleep") as dormir:
            self.assertEqual(radar.baixar(url), b"<rss/>")
        self.assertEqual(baixar.call_count, 2)
        dormir.assert_called_once()

    def test_outro_erro_ou_segundo_429_desiste(self):
        url = radar.url_google_news("Batman", "en", 1)
        with patch.object(radar, "_baixar", side_effect=[self.erro(429), self.erro(429)]), patch.object(radar.time, "sleep"):
            with self.assertRaises(Exception):
                radar.baixar(url)
        with patch.object(radar, "_baixar", side_effect=[self.erro(500)]) as baixar, patch.object(radar.time, "sleep"):
            with self.assertRaises(Exception):
                radar.baixar(url)
        self.assertEqual(baixar.call_count, 1)


class GoogleNewsTests(unittest.TestCase):
    def test_links_que_nao_sao_do_google_ficam_como_estao(self):
        with patch.object(radar, "baixar", side_effect=AssertionError("não deveria acessar a rede")):
            self.assertEqual(radar.resolver_google_news("https://example.com/noticia"), "")

    def test_link_resolvido_vai_para_o_site_com_marcas(self):
        agora = dt.datetime(2026, 10, 28, 2, tzinfo=dt.timezone.utc)
        n = radar.Noticia(titulo="Dublador de Goku faleceu aos 80 anos", link="https://example.com/materia",
                          resumo="", data=agora, fonte="Fonte", pais="BR", imagem="https://example.com/foto.jpg",
                          categorias=["animes"], via_google=True, link_resolvido=True, luto=True)
        with patch.object(radar, "completar_foto", side_effect=lambda a: a):
            artigos = radar.gerar_json({"luto": [n]}, agora)["articles"]
        self.assertEqual(len(artigos), 1)
        self.assertEqual(artigos[0]["sourceUrl"], "https://example.com/materia")
        self.assertIn("luto", artigos[0]["tags"])


if __name__ == "__main__":
    unittest.main()
