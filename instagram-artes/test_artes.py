"""Testes do gerador de artes do Instagram.

Rode da raiz do repositório:  python3 -m unittest discover -s instagram-artes -p 'test_*.py'
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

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
        "id": f"radar-{i:016x}", "title": f"Notícia número {i} sobre um filme", "excerpt": "Resumo da notícia. Mais detalhes aqui.",
        "category": "cinema", "publishedAt": f"2026-12-0{i}T10:00:00Z", "sourceName": "Omelete",
        "sourceUrl": f"https://exemplo.com/{i}", "image": f"https://exemplo.com/{i}.jpg", "tags": [],
    }
    base.update(extra)
    return base


class Escolha(unittest.TestCase):
    def test_mais_recentes_primeiro_e_sem_repetir(self):
        lista = [artigo(1), artigo(3), artigo(2), artigo(4, title="Notícia número 3 sobre um filme")]
        escolhidos = g.escolher(lista, 10)
        self.assertEqual([a["publishedAt"][:10] for a in escolhidos], ["2026-12-04", "2026-12-02", "2026-12-01"])

    def test_pula_noticia_sem_foto(self):
        self.assertEqual(g.escolher([artigo(1, image=""), artigo(2)], 5), [artigo(2)])

    def test_respeita_quantidade(self):
        self.assertEqual(len(g.escolher([artigo(i) for i in range(1, 9)], 3)), 3)


class Legenda(unittest.TestCase):
    def test_estrofes_creditos_e_hashtags(self):
        texto = g.legenda(artigo(1))
        blocos = texto.split("\n\n")
        self.assertGreaterEqual(len(blocos), 4)
        self.assertIn("Fonte: Omelete", texto)
        self.assertIn("Imagem: Reprodução/Omelete", texto)
        tags = re.findall(r"#\w+", texto)
        self.assertLessEqual(len(tags), g.MAX_HASHTAGS)
        self.assertEqual(tags[-1], "#geekemorbita")

    def test_no_maximo_um_emoji(self):
        emojis = re.findall(r"[\U0001F300-\U0001FAFF☀-➿]", g.legenda(artigo(1)))
        self.assertLessEqual(len(emojis), 1)

    def test_luto_tem_pergunta_respeitosa(self):
        texto = g.legenda(artigo(1, tags=["luto"]))
        self.assertIn("marcou você", texto)
        self.assertIn("#homenagem", texto)

    def test_hashtags_nunca_passam_de_cinco(self):
        for cat in list(g.HASHTAGS_CATEGORIA) + ["outra"]:
            tags = g.hashtags(artigo(1, category=cat, tags=["luto"]))
            self.assertLessEqual(len(tags), 5)
            self.assertEqual(tags[-1], "#geekemorbita")

    def test_resumo_longo_corta_em_frase(self):
        longo = "Primeira frase bem comprida sobre o filme novo que estreia. " * 10
        self.assertLessEqual(len(g._resumo(longo)), 321)


class Titulo(unittest.TestCase):
    medir = staticmethod(lambda t: len(t) * 10.0)

    def test_evita_palavra_sozinha_na_ultima_linha(self):
        linhas = g.quebrar_bonito("A AMEAÇA EM CADA FILME DOS VINGADORES", 330, self.medir)
        self.assertGreater(len(linhas[-1].split()), 1, linhas)

    def test_evita_linha_terminando_em_preposicao(self):
        linhas = g.quebrar_bonito("FRANK MILLER AUTOR DE BATMAN MORRE AOS SESSENTA ANOS", 240, self.medir)
        for linha in linhas[:-1]:
            self.assertNotIn(linha.split()[-1], g.CURTAS, linhas)

    def test_quebra_simples_cabe_na_largura(self):
        for linha in g.quebrar("UM DOIS TRES QUATRO CINCO SEIS SETE", 120, self.medir):
            self.assertLessEqual(self.medir(linha), 120)

    def test_slug(self):
        self.assertEqual(g.slug("Vingadores: Doutor Destino é o maior!"), "vingadores-doutor-destino-e-o-maior")


class Release(unittest.TestCase):
    itens = [{"numero": 1, "arquivo": "01-x.jpg", "titulo": 'Filme "novo" & mais', "fonte": "Omelete",
              "url": "https://exemplo.com/1", "legenda": "Legenda\n\n#geekemorbita"}]

    def test_previa_de_cada_arte_quando_sabe_o_repositorio(self):
        notas = g.notas_da_release(self.itens, "2026-12-09T10:00:00Z", "dono/repo")
        url = "https://github.com/dono/repo/releases/download/artes/01-x.jpg"
        self.assertIn(f'<a href="{url}"><img src="{url}"', notas)
        self.assertIn('alt="Filme &quot;novo&quot; &amp; mais"', notas)
        self.assertIn("```text", notas)

    def test_sem_repositorio_nao_quebra(self):
        notas = g.notas_da_release(self.itens, "2026-12-09T10:00:00Z")
        self.assertNotIn("<img", notas)
        self.assertIn("Assets", notas)


@unittest.skipUnless(TEM_PILLOW, "precisa do Pillow e da fonte Inter")
class Desenho(unittest.TestCase):
    def foto(self, w=1600, h=900):
        return Image.new("RGB", (w, h), (30, 90, 160))

    def test_arte_no_tamanho_do_feed_com_faixa_branca(self):
        im = g.arte("Novo filme dos Simpsons zoa os Vingadores", self.foto())
        self.assertEqual(im.size, (1080, 1350))
        self.assertEqual(im.getpixel((1000, 20)), (255, 255, 255))      # faixa branca no topo
        self.assertEqual(im.getpixel((540, 1000)), (30, 90, 160))       # foto embaixo

    def test_titulo_longo_diminui_a_letra_e_cabe(self):
        L = g.layout_titulo("Frank Miller, autor de Batman: O Cavaleiro das Trevas, Sin City e 300, morre aos 69 anos")
        self.assertLessEqual(L["tamanho"], 56)
        self.assertLessEqual(L["faixa"], 1350 * 0.40 + 1)

    def test_gerar_pula_foto_que_falha_e_escreve_legendas(self):
        def baixar(url):
            if url.endswith("2.jpg"):
                raise OSError("fora do ar")
            return self.foto(800, 1000)
        with tempfile.TemporaryDirectory() as tmp:
            news = Path(tmp) / "news.json"
            news.write_text(json.dumps({"updatedAt": "2026-12-09T10:00:00Z", "articles": [artigo(i) for i in (1, 2, 3)]}), encoding="utf-8")
            feitos = g.gerar(news, Path(tmp) / "artes", 5, baixar=baixar)
            self.assertEqual([f["numero"] for f in feitos], [1, 2])
            arquivos = sorted(p.name for p in (Path(tmp) / "artes").iterdir())
            self.assertIn("legendas.txt", arquivos)
            self.assertIn("LEIA.md", arquivos)
            self.assertTrue(any(a.startswith("01-") and a.endswith(".jpg") for a in arquivos))
            leia = (Path(tmp) / "artes" / "LEIA.md").read_text(encoding="utf-8")
            self.assertEqual(leia.count("```text"), 2)


if __name__ == "__main__":
    unittest.main()
