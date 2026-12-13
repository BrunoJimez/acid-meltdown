# ACID MELTDOWN

**nick land, mark fisher e a máquina que comeu o amanhã**

▶ **Assista ao filme:** https://youtu.be/xMPJAIbs68Q

Ensaio audiovisual em ASCII art sobre o futuro que parou de acontecer.
15 minutos · 9 capítulos · narração em português (pt-BR) · trilha original sintetizada do zero.

![still](docs/still-cancelled.jpg)
![still](docs/still-hauntology.jpg)
![still](docs/still-acid.jpg)

---

## Sobre

Em 2009, Mark Fisher publicou *Capitalist Realism* e deu nome ao que muita gente já sentia:
é mais fácil imaginar o fim do mundo do que o fim do capitalismo. Nick Land, seu professor
em Warwick nos anos 90, chegara antes a uma conclusão mais sombria: o capital não é uma
economia, é uma inteligência artificial que nos usa como substrato.

O filme atravessa os dois pensamentos, o CCRU, a cibercultura britânica, a hauntologia e as
duas respostas que ganharam o nome de aceleracionismo, tudo desenhado por um motor de
caracteres próprio.

## Capítulos

| | | |
|---|---|---|
| 0:00 | BOOT | 0–80 s |
| 1:20 | I · O futuro foi cancelado | 80–200 |
| 3:20 | II · Meltdown | 200–330 |
| 5:30 | III · Hauntology | 330–450 |
| 7:30 | IV · Ontologia empresarial | 450–560 |
| 9:20 | V · Acelere | 560–670 |
| 11:10 | VI · Comunismo ácido | 670–790 |
| 13:10 | VII · O lado de fora | 790–860 |
| 14:20 | Coda / Créditos | 860–900 |

## Ficha técnica

- **Realização:** subQ · 2026
- **Imagem:** motor ASCII próprio, grade 320×90, supersampling 2×, bloom aditivo
- **Trilha:** síntese original (breakcore, jungle, techno industrial, acid trance, drum & bass)
- **Formato:** 1920×1080 · 30 fps · H.264 + AAC
- **Licença:** CC BY-NC-SA 4.0

## Estrutura

```
index.html                  composição principal (900 s)
compositions/               os 9 capítulos (00_boot … 08_coda)
assets/
  ascii.js                  motor ASCII (canvas → glifos)
  scene.js                  shell das cenas (câmera, ambiente, narração, timeline)
  kit.js                    fonte bitmap 5×7 e helpers
  music.m4a                 trilha (AAC 320k)
music/gen.py                gerador da trilha (numpy/scipy/pedalboard)
tools/
  dev.py                    páginas de preview
  assemble.py               concatena capítulos + muxa a trilha
  check_motion.py           métrica de movimento por capítulo
  insta_sheet.py            contact sheets de referências
SCRIPT.md                   roteiro completo (pt-BR)
DELIVERY.md                 título, sinopse, créditos, fontes
DOCUMENTACAO.md             processo de produção e resolução de problemas
STATUS.md                   estado atual
```

## Como reproduzir

Requer Node.js 22+, FFmpeg e (para a trilha) Python com `numpy`, `scipy` e `pedalboard`.

```bash
# preview
python tools/dev.py
# abra _dev/_dev_03_hauntology.html?t=60 no navegador

# validação
npx hyperframes@0.10.15 check
npx hyperframes@0.10.15 lint

# render de um capítulo
npx hyperframes@0.10.15 render --quality looks --gpu --workers 6 \
  -c compositions/03_hauntology.html -o renders/chap_03.mp4
```

> **Importante:** renderize **cada capítulo isoladamente** (`-c`) e monte no final.
> Renderizar o `index.html` com as 9 sub-composições aninhadas congela a captura de tela.
> O diagnóstico completo está em [DOCUMENTACAO.md](DOCUMENTACAO.md).

Montagem final:

```bash
python tools/assemble.py
```

Trilha:

```bash
python music/gen.py
```

## O que este repositório não inclui

- O filme renderizado (grande demais para o Git).
- O master em WAV da trilha (regenerável com `music/gen.py`).
- Os vídeos de referência do Instagram (conteúdo de terceiros).

## Créditos e fontes

Roteiro, direção, imagem, som e montagem: **subQ**. Referências visuais: ztryfu, dwcminh.ascii
e os perfis citados em DELIVERY.md. Feito com [HyperFrames](https://hyperframes.dev).

## Licença

[CC BY-NC-SA 4.0](LICENSE.md) — você pode reproduzir, remixar e compartilhar com atribuição,
sem uso comercial, mantendo a mesma licença.
