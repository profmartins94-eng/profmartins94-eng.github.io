# Artes para o Instagram

Robô que transforma as notícias do radar em artes prontas para o Instagram do
@geekemorbita: faixa branca com o logo, o nome, o selo de verificado, o @ e o título; a foto
da notícia embaixo; o logo no canto.

## Onde ficam as artes

Na página **https://profmartins94-eng.github.io/criador/**, com cinco abas:

- **Marvel · DC · HP**: Marvel, DC, Harry Potter, Doomsday, Batman, Liga da Justiça e tudo
  ligado a eles;
- **Marvel** e **DC**: cada uma só com a sua franquia, com tudo dela (heróis, vilões, filmes,
  séries, HQs e games). Essas artes também aparecem em Marvel · DC · HP;
- **Mais notícias**: luto, escalações, trailers e estreias de filmes, séries, animes e games;
- **Perfil**: o logo e o @ que vão na arte, com o botão para trocar.

No topo, **Arte para: Geek em Órbita | Órbita News | páginas parceiras** escolhe o perfil: cada
arte sai numa versão para cada um, e a escolha troca a arte, o logo, o @ e a hashtag da página no
fim da legenda. A versão Órbita News é a da conta das postagens automáticas (@orbitanewsbr).
As páginas parceiras (de amigos) são só para baixar e mandar: nunca são postadas sozinhas.

Cada arte tem os botões **Baixar arte**, **Copiar legenda** e **Editar banner** (troca o texto
da faixa branca e refaz a arte na hora), e a caixa **Já postei**. A página marca as artes
**novas** desde a sua última visita.

As artes **se acumulam**: cada rodada só acrescenta as notícias novas, e nada sai antes de
7 dias. Se você ficar horas sem abrir, as artes continuam lá, separadas por dia. O teto é de
950 artes (as mais novas ficam), porque o GitHub aceita no máximo 1000 arquivos por release.

## O que o robô escolhe

Depois de cada rodada do Radar Geek, o workflow **Artes para o Instagram** lê
`noticias/news.json` e dá pontos para o que é a cara da página: luto, escalação, Marvel, DC e
Harry Potter, trailer, pôster, estreia, temporada nova, e notícia dos sites de referência
(Omelete, Collider, Jovem Nerd, IGN Brasil…). Fica de fora o que não combina: novela, cantor,
jogo de celular, TV, promoção e memes (memes têm outro formato de post).

As palavras de Marvel e DC são as mesmas do radar (`CATEGORIAS` em `radar-geek/radar_geek.py`);
as que faltam e as de Harry Potter estão em `FRANQUIAS_EXTRAS`, no gerador.

## Legendas

Sempre em estrofes, com fonte, crédito da imagem e **exatamente 5 hashtags** (a última é a da
página).

- **Sem IA** (padrão): manchete, o resumo da matéria, uma pergunta que combina com a notícia
  (crítica, trailer, rumor, luto…), créditos e hashtags.
- **Com IA**: gancho, o que aconteceu, algo a mais, a opinião da página e uma pergunta concreta,
  escritos a partir do texto da matéria. A IA também sugere títulos para o banner, que aparecem
  no editor da página.

### Legenda com IA

Serve chave do **Gemini** (Google) ou da **Anthropic**. A chave nunca vai no código nem em
conversa: ela fica guardada nos segredos do repositório.

1. Pegue a chave:
   - Gemini: https://aistudio.google.com/apikey (*Create API key*). Tem plano gratuito, com limite
     de pedidos por dia; no gratuito, o Google pode usar o que é enviado para melhorar os produtos
     dele (o robô só manda notícias públicas).
   - Anthropic: https://console.anthropic.com (menu *API Keys*). Cobrado na conta da Anthropic.
2. No GitHub, abra o repositório > *Settings* > *Secrets and variables* > *Actions* >
   *New repository secret*. Nome: `GEMINI_API_KEY` (ou `ANTHROPIC_API_KEY`). Valor: a chave.
3. Pronto: a próxima rodada já escreve com IA. Cada notícia ganha legenda da IA uma vez só, com
   até 10 por rodada (`MAX_LEGENDAS_IA`). No Gemini, o robô espera uns segundos entre um pedido e
   outro para caber no limite por minuto.

Se o Gemini estiver lotado ("high demand"), o robô espera e tenta de novo; se continuar, usa
outro modelo do Gemini (`gemini-flash-lite-latest`). As artes das
últimas 48 horas que ficaram com a legenda do modelo pronto ganham a da IA nas rodadas
seguintes; o banner delas não muda, e os títulos da IA aparecem como sugestões no editor.

Com as duas chaves, vale a da Anthropic. Os modelos padrão são `gemini-flash-latest` (o Flash
mais novo do Google) e `claude-opus-5-5`. Para trocar, crie a variável `MODELO_LEGENDA` em
*Settings* > *Secrets and variables* > *Actions* > *Variables* (por exemplo, `gemini-2.5-pro`); um
modelo de outro fornecedor que não o da chave é ignorado.

A IA só usa fatos da manchete e do texto da matéria; a opinião da página é opinião, não fato
novo. Sem a chave, ou se a IA falhar, a legenda sai do modelo pronto: o robô nunca para por
causa dela.

## Postagem automática (Órbita News)

Depois de cada rodada, o robô posta sozinho na **@orbitanewsbr** as artes novas, na versão
Órbita News, com a legenda terminando em `#orbitanewsbr`. Não passa por conferência. Com
`"facebook": true` em `postagem.json`, a mesma arte e a mesma legenda vão também para a
**Página do Facebook da Órbita News** (a mesma Página ligada ao Instagram).

- Facebook: o robô pede à Meta o token da Página com o `INSTAGRAM_TOKEN`, que precisa da permissão
  `pages_manage_posts`. Sem ela, o Instagram segue normal e o log avisa. Para testar sem postar: aba
  Ações > Artes para o Instagram > Run workflow > postagem: `conferir` (mostra a linha `facebook:`).
  Um erro do Facebook não para o Instagram, e o contrário também não.

- Limites em `postagem.json`: até 4 por rodada (`por_rodada`), 40 a cada 24 horas (`por_dia`;
  a Meta aceita até 100 no Instagram, mas em 10/dez/2026 ela bloqueou a conta de desenvolvedor por
  "atividade incomum" com ~95 por dia, e o dono baixou para 40), 5 minutos entre um post e outro da mesma
  rodada (`intervalo_minutos`) e só artes feitas nas últimas 8 horas (`horas_max`). Primeiro vão as da rodada
  mais nova, com legenda da IA e mais pontos. Para pausar, troque `"ligado": true` por `false`.
- Usa o token do usuário do sistema "robo-orbita" (Meta), guardado no segredo
  `INSTAGRAM_TOKEN`. Ele não vence. Sem o segredo, nada é postado.
- A Meta busca a imagem num endereço público: o robô a coloca em `postar/` no branch
  `artes-dados`, posta e depois apaga. O que foi postado fica anotado em `postados.json` (14 dias).
- Para testar o token sem postar: aba Ações > Artes para o Instagram > Run workflow >
  postagem: `conferir`. Para uma rodada sem postar: `nao`.

## Páginas parceiras

A lista fica em `perfis-extras.json` (id, nome, arroba e o nome do arquivo do logo, que fica
nesta pasta). Para acrescentar uma página: ponha o logo aqui (de preferência quadrado) e uma
linha nova na lista, com um `id` só de letras minúsculas e números (nem `principal` nem `auto`).
Na rodada seguinte o robô cria as releases `perfil-<id>` e `artes-<id>`, e as artes antigas
ganham a versão da página nova aos poucos (até 150 por rodada). Tirar a página da lista tira o
botão dela do criador.

## Trocar o logo e o @

Cada perfil tem a sua release: **perfil** (Geek em Órbita), **perfil-automatico** (Órbita News)
e `perfil-<id>` (cada página parceira).
Abra a release do perfil (ou o botão *Trocar logo e @* na aba Perfil da página),
toque no lápis, mude as linhas `nome:` e `arroba:` e, para trocar o logo, arraste a imagem nova
para *Attach binaries*. Ao salvar, o robô roda de novo e as artes novas já saem com o perfil novo.

## Onde cada coisa fica

| O quê | Onde |
| --- | --- |
| Artes prontas (`.jpg`) e `legendas.txt` | release `artes` (acumula 7 dias, até 950 artes) |
| Lista das artes, legendas e sugestões de banner (`artes.json`), foto base de cada arte e o logo | branch `artes-dados` (só a última versão) |
| A mesma arte com o perfil da conta automática (`-auto.jpg`) | release `artes-auto` |
| A mesma arte com o perfil de cada página parceira (`-<id>.jpg`) | release `artes-<id>` |
| Lista das páginas parceiras e os logos delas | `perfis-extras.json` e os logos nesta pasta |
| Nome, @ e logo | releases `perfil` e `perfil-automatico` (padrão: `logo-orbita-news.png`) |
| Página das abas e do editor | `criador/index.html` (GitHub Pages) |

## Regras

- O gerador **não mexe no radar** nem nos arquivos de `noticias/`; só lê `noticias/news.json` e
  usa as listas de palavras do radar.
- Ele usa Pillow, a fonte Inter e o SDK `anthropic`, instalados só no workflow dele (o Gemini
  vai pela biblioteca padrão). O radar
  continua só com a biblioteca padrão do Python.
- Nada vai para o `main`: as artes ficam na release e os dados no branch `artes-dados`.
- Notícia cuja foto não baixa é tentada de novo nas próximas rodadas (até 3 vezes).
- O editor da página (`criador/index.html`) desenha a arte igual à função `arte()` do gerador:
  mudou uma, mude a outra.

## Rodar no computador

```bash
pip install Pillow anthropic
python3 instagram-artes/gerar_artes.py --news noticias/news.json --saida saida --sem-ia
python3 -m unittest discover -s instagram-artes -p 'test_*.py'
```

No Linux, a fonte vem de `sudo apt-get install fonts-inter`. Em outro sistema, coloque
`Inter-Bold.otf` e `Inter-Regular.otf` numa pasta `instagram-artes/fontes/`.
