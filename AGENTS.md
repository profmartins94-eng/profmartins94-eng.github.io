# Regras para agentes (Codex, Claude e outros)

Este repositório faz duas coisas que estão no ar:

1. Publica a página **https://profmartins94-eng.github.io/noticias/** (GitHub Pages).
2. Alimenta o site **Geek em Órbita** (geekemorbita.com.br, na Vercel) pelo arquivo
   `noticias/news.json`, que o site lê ao abrir e durante a navegação.

O radar (`radar-geek/radar_geek.py`) roda sozinho no GitHub Actions. Qualquer erro aqui
derruba as notícias dos dois sites. **Leia tudo abaixo antes de mudar qualquer coisa.**

## Antes de qualquer envio

- Rode `python3 -m unittest discover -s radar-geek -p 'test_*.py'` a partir da raiz.
  Todos os testes precisam passar, e o workflow roda os mesmos testes antes do radar.
  - `test_news_export.py`: contrato do JSON que o Geek em Órbita consome.
  - `test_secoes.py`: seções do radar e casos reais que já deram problema.
- Mexeu em `instagram-artes/`? Rode também `python3 -m unittest discover -s instagram-artes -p 'test_*.py'`
  (precisa de Pillow e da fonte Inter: `pip install Pillow` e `apt-get install fonts-inter`).
- Acrescente um teste para cada mudança de comportamento. Não apague nem afrouxe teste
  existente para fazer uma mudança passar.
- O radar usa só a biblioteca padrão do Python 3.8+. Não adicione dependências.

## O que não pode quebrar

### Contrato do `noticias/news.json` (o site Geek em Órbita depende dele)
- `schemaVersion: 1`, `updatedAt` (UTC, ISO com `Z`) e `articles`.
- Cada artigo tem: `id`, `title`, `excerpt`, `body`, `category`, `categoryName`,
  `publishedAt`, `displayDate`, `sourceName`, `sourceUrl`, `image`, `alt`,
  `imageCredit`, `syndicated`, `meme`, `translated`, `originalTitle` e `tags`.
- `category` só pode ser `games`, `cinema`, `animacao`, `colecionaveis` ou `geek`.
- `tags` é opcional e pode ter `escalacao`, `luto`, `analise`, `evento` e `furo`.
  Use para selos no site; artigo sem `tags` continua válido.
- **Só acrescente campos novos, e opcionais.** Não renomeie, não remova e não mude o
  significado de campo existente. Se o site precisar de algo novo, acrescente aqui com
  teste em `test_news_export.py` antes de usar no site.
- Os ids `radar-<16 hex>`, `noticias/archive-index.json` e `noticias/artigos/`
  preservam as URLs antigas de cada notícia. Não apague nem mude o formato.
- Notícia sem foto real, sem data original ou sem link público não entra. Uma rodada
  sem resultados preserva a edição anterior.

### Arquivos gerados
- `noticias/index.html`, `noticias/news.json`, `noticias/archive-index.json` e
  `noticias/artigos/` são gerados pelo robô a cada ~2 horas. **Não edite à mão**: a
  próxima rodada sobrescreve. Mude o gerador em `radar_geek.py`.

### Seções do radar
- A página tem as seções Escalações & Bastidores (inclui diretores), Luto no mundo geek,
  Análises & primeiras reações, Eventos, Saiu lá fora primeiro, Memes e as categorias
  (DC, Marvel, Animes, Games, Desenhos, Quadrinhos, Cultura Pop). Não remova seção.
- As seções DC e Marvel têm espaço maior que o `--max` (`LIMITE_POR_SECAO`), e as notícias delas
  achadas no Google vão na frente na busca do link original: o dono quer as duas o mais completas
  possível. As buscas do Google Notícias vão no máximo 4 por vez, com uma nova tentativa se ele
  barrar (erro 429).
- A prioridade de cada notícia está em `secao_da()`: meme, luto, escalação, análise,
  evento, furo e, por último, categoria.

### Filtros que existem por um motivo (cada um veio de um erro real)
- `PADROES_ADULTO`: o site é público; nada de conteúdo adulto.
- `REDES_SOCIAIS`: posts de Facebook, X etc. que o Google Notícias mistura não são notícia.
- `RELEASES_DE_EMPRESA`: PR Newswire, PRWeb, Business Wire etc. são anúncio pago, não notícia.
- "DC" sozinho em busca do Google não basta: na Índia "DC" é cargo público. As buscas
  usam `"DC Studios" OR DCU`. "AC/DC" vira `acdc` na normalização.
- "State of Play" foi tirado de propósito das palavras-chave e dos eventos: é expressão
  comum em inglês (futebol, política).
- `PADROES_NAO_LUTO`: morte de personagem (spoiler) não é luto.
- `PADROES_IGNORAR`: promoções, guias, códigos e notícias policiais.

### Fontes
- As URLs em `FONTES` foram testadas a partir do GitHub Actions (out/2026). Alguns
  ambientes de agente bloqueiam a rede, então "não abriu aqui" não quer dizer que a fonte
  morreu. Teste no Actions antes de trocar ou remover.
- Canais do YouTube ficaram de fora porque o YouTube bloqueia leitura automática vinda do
  GitHub. Não tente contornar bloqueio de site (cookies falsos, disfarce de navegador);
  o caminho certo é a API oficial do YouTube, com chave do dono do repositório.
- DC: buscas próprias no Google News (geral, diretores e chefes, troca de elenco, o elenco antigo do
  DCEU e os grandes sites) e os feeds da tag DC de Deadline, Variety, THR, Bleeding Cool e AIPT
  (`tema: "dc"`: tudo ali é DC). Pedido do dono (dez/2026). Não tire.
- Marvel: o mesmo conjunto da DC (geral, diretores e chefes, troca de elenco, elenco antigo,
  grandes sites e os feeds da tag Marvel dos mesmos sites, `tema: "marvel"`). Não tire.
- GTA 6 e Star Wars têm buscas próprias no Google News (Brasil e EUA) porque o dono quer os
  dois sempre no radar. Não tire. Eles não ganham prioridade na pontuação (o dono pediu assim).

### Agendamento e publicação (`.github/workflows/radar-geek.yml`)
- O cron roda **toda hora** e o job `verificar` só deixa atualizar quando a última
  atualização tem mais de 110 minutos. Isso compensa as rodadas que o GitHub pula.
  Não volte para um cron de 3 em 3 horas.
- Mesmo assim, o GitHub pula a maior parte das rodadas agendadas: de 22/nov a 9/dez/2026 o cron
  de hora em hora só disparou a cada 6 a 12 horas. Por isso existe o **Relógio do Radar**
  (`.github/workflows/relogio-radar.yml`): ele confere a idade de `noticias/news.json` a cada
  10 minutos e, passando de 115 minutos, chama o Radar Geek (o mesmo que o botão Run workflow).
  Antes da vaga de 6 horas acabar, chama a si mesmo de novo. Não remova o relógio nem o cron
  do radar (um é a reserva do outro).
- Rodada do radar pedida pelo relógio (token do próprio GitHub) não dispara o "Artes para o
  Instagram" por `workflow_run`: o GitHub não deixa um robô acionar outro assim. Por isso o
  relógio espera o radar que ele chamou terminar e chama o robô das artes. Não tire esse passo.
- Push feito por robô não dispara o GitHub Pages sozinho; por isso o workflow pede o
  build pela API. Conflito entre duas rodadas se resolve com `git pull --rebase -X theirs`
  (fica a página mais nova). Não remova esses passos.

### Artes para o Instagram (`instagram-artes/` e `.github/workflows/artes-instagram.yml`)
- Robô separado do radar: depois de cada rodada do Radar Geek, monta as artes das notícias
  novas com a cara do @geekemorbita (aba especial para Marvel, DC e Harry Potter) e mostra tudo
  em `criador/index.html` (https://profmartins94-eng.github.io/criador/).
- Só **lê** `noticias/news.json` e importa as listas de palavras do radar. Não altera o radar,
  não grava em `noticias/` e nunca grava no `main`: as artes vão para a release `artes`, os
  dados (`artes.json`, fotos base, logo) para o branch `artes-dados` (só a última versão, com
  push forçado de propósito) e o perfil (nome, @, logo) fica na release `perfil`. Cada arte também
  sai com o perfil da conta das postagens automáticas (Órbita News, release `perfil-automatico`),
  na release `artes-auto`; a página do criador escolhe o perfil no topo. Se ele falhar,
  as notícias dos dois sites seguem normais. Mantenha assim.
- Abas Marvel e DC do criador: cada uma mostra toda arte com a franquia em `franquias` (a arte
  também fica em Marvel · DC · HP). `atualizar_franquias()` acrescenta franquias às artes antigas e nunca tira.
- Páginas parceiras (de amigos do dono): ficam em `instagram-artes/perfis-extras.json`, com o logo
  na mesma pasta. Cada arte também sai com o perfil de cada uma (release `artes-<id>`; nome, @ e logo
  trocam na release `perfil-<id>`) e aparecem no "Arte para" do criador. Elas **nunca** são
  postadas sozinhas: a postagem automática é só da @orbitanewsbr.
- As artes se acumulam por 7 dias: uma rodada não pode apagar as artes das anteriores. O teto é
  `MAX_ARTES_GUARDADAS` (950, as mais novas ficam), porque o GitHub aceita no máximo 1000 arquivos por
  release: com ~170 artes por dia, a release `artes` encheu, o upload falhou e o robô (e a postagem
  automática) ficou parado de 14 a 18/dez/2026. No passo Publicar, a limpeza das releases vem antes do
  upload. Não inverta a ordem nem tire o teto.
- Usa Pillow, a fonte Inter e o SDK `anthropic`, instalados só no workflow dele. Não leve
  nenhum deles para o radar.
- Legenda sempre com exatamente 5 hashtags. Com o segredo `GEMINI_API_KEY` ou `ANTHROPIC_API_KEY`,
  a IA escreve a legenda e sugere títulos de banner usando só fatos da matéria; sem eles, sai do
  modelo pronto. A chave vai só no cabeçalho do pedido (nunca no endereço nem no log).
  Não faça o robô inventar curiosidade ou fato, e não deixe a IA travar o robô.
- O editor de banner de `criador/index.html` desenha igual à função `arte()` do gerador.
- Postagem automática (`instagram-artes/postar_instagram.py`): posta sozinha na @orbitanewsbr e na
  Página do Facebook da Órbita News (`"facebook": true`), sem conferência, nos limites de
  `instagram-artes/postagem.json`. O token da Página é pedido à Meta a cada rodada e fica só na
  memória, também só no cabeçalho. O token (segredo `INSTAGRAM_TOKEN`)
  vai só no cabeçalho do pedido, nunca em log, endereço ou código. Só o perfil automático é postado;
  o Geek em Órbita continua manual. Não aumente os limites sem o dono pedir: conta que posta
  demais é bloqueada como spam. Já aconteceu: com ~95 posts por dia, a Meta travou a conta de
  desenvolvedor por "atividade incomum" (10/dez/2026, erro "API access blocked", código 200) e o
  dono baixou para 40 por dia.

## Posts feitos à mão para o @geekemorbita (pedidos do dono)
Quando o dono pede um post, banner, meme, montagem, lista ou comparação para o Instagram:
- **Todo post leva o padrão da página, sem exceção:** faixa branca em cima com o logo redondo,
  "Geek em Órbita", o selo azul de verificado, o @geekemorbita e o título em maiúsculas (Inter Bold,
  até 56 px); as imagens embaixo; e o nosso logo a 35% no canto de baixo à direita. Vale também para
  meme e montagem. Use `arte()` de `instagram-artes/gerar_artes.py` (ou o mesmo desenho em escala
  maior). Em carrossel, o banner vai no 1º slide e a marca nos outros. Quando a imagem precisa de
  espaço (meme, montagem), o banner fica fininho, com o título numa linha só, sem cortar rostos.
- Nunca cortar cabeça ou rosto, e nunca quebrar um nome em duas linhas.
- **A imagem ocupa a largura toda, sem faixa nem fundo desfocado nos lados.** Se ela não couber
  embaixo do banner sem cortar o que importa (imagem em pé, de celular), não monte: avise o dono e
  peça outra imagem (16/dez/2026: "fica horrível").
- Texto em cima de imagem tem que aparecer bem (contorno ou fundo escuro).
- Marca, contador, barra do celular e legenda de outra página saem da imagem; o crédito vai só na
  legenda do post. Desenho de outro artista (fan art) não leva a nossa marca, só o crédito.
- Só fatos conferidos. Boato e imagem feita por IA ou por fã levam aviso.
- Legenda do post: em estrofes (gancho, o que aconteceu, algo a mais, a voz da página, uma pergunta,
  fontes e créditos, hashtags), no máximo 1 emoji e exatamente 5 hashtags, a última #geekemorbita.
  Meme tem legenda curta. A mensagem que entrega a legenda traz só a legenda e as hashtags, para o
  dono copiar e colar.
- **Na resposta que entrega a legenda, não escreva nenhuma outra palavra, nem antes de usar
  ferramentas.** O app do dono junta todo o texto da resposta numa mensagem só, e ele copia tudo direto
  para o Instagram: um recado em cima da legenda já foi parar no post (14/dez/2026). Recado, aviso,
  correção ou desculpa vão no texto do card do arquivo enviado ou no resumo da caixa de próximo passo,
  nunca no texto da resposta junto com a legenda.
- Saída em alta: 2160×2700 (o dobro de 1080×1350); 4K (3840×4800) quando as fotos aguentam.

## Privacidade e histórico (muito importante)
- O histórico do `main` foi limpo: saíram dados pessoais e projetos de trabalho, que
  agora ficam num repositório **privado**. Este repositório guarda só o site de notícias
  e o radar. Não traga outros projetos para cá sem o dono pedir.
- **Nunca faça force-push no `main`** e não faça merge de branches antigos neste
  repositório, porque eles podem ter o histórico de antes da limpeza.
- Não comite chaves, senhas, configs do Firebase nem dados de terceiros: o
  repositório é público.
