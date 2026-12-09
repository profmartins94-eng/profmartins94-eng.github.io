# Artes para o Instagram

Robô que transforma as notícias do radar em artes prontas para o Instagram do
@geekemorbita, no mesmo padrão do Estúdio: faixa branca com o logo, o nome, o selo de
verificado, o @ e o título em caixa alta; a foto da notícia embaixo; nosso logo no canto.

## Onde ficam as artes

Depois de cada rodada do Radar Geek, o workflow **Artes para o Instagram** gera as artes das
12 notícias mais recentes e publica tudo na release **artes** do repositório
(aba *Releases* > *Artes para o Instagram*):

- cada arte é um `.jpg` na lista **Assets**, no fim da página;
- a legenda de cada arte aparece na própria página, num bloco com botão de copiar;
- o arquivo `legendas.txt` traz todas as legendas juntas.

As legendas são rascunhos: o robô usa só o título, o resumo, a fonte e a categoria da notícia,
sem inventar fatos. Para deixar a legenda no padrão completo (curiosidade e a voz da página),
use o botão **Escrever com IA** do Estúdio.

## Regras

- O gerador **não mexe no radar** nem nos arquivos de `noticias/`; só lê `noticias/news.json`.
- Ele usa Pillow e a fonte Inter, instalados só no workflow dele. O radar continua só com a
  biblioteca padrão do Python.
- Nada é commitado: as artes vão para a release, que não entra no histórico do git.
- Notícia cuja foto não baixa é pulada.

## Rodar no computador

```bash
pip install Pillow
python3 instagram-artes/gerar_artes.py --news noticias/news.json --saida artes --quantidade 12
python3 -m unittest discover -s instagram-artes -p 'test_*.py'
```

No Linux, a fonte vem de `sudo apt-get install fonts-inter`. Em outro sistema, coloque
`Inter-Bold.otf` e `Inter-Regular.otf` numa pasta `instagram-artes/fontes/`.
