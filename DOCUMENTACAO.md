# ACID MELTDOWN — Documentação de produção e resolução de problemas

Registro completo do processo, dos becos sem saída e da solução final, para reutilizar
em próximas obras. Complementa `README.md` (estrutura) e `DELIVERY.md` (entrega).

---

## 1. Visão geral

Ensaios audiovisuais em ASCII art sobre ideias (no caso: Nick Land, Mark Fisher e
aceleracionismo), 15 min, 9 capítulos, narração em pt-BR, trilha sintetizada do zero.

Pipeline:

```
composições HTML (GSAP + canvas)
        │
        ▼
motor ASCII próprio (assets/ascii.js)  ── grade 320×90, supersampling 2×, paleta
        │
        ▼
HyperFrames 0.10.15 (captura no Chrome headless → MP4)
        │
        ▼
ffmpeg (montagem, áudio AAC, NVENC)
```

Hardware usado: NVIDIA RTX 4060 8 GB + AMD Ryzen 5 4600G (6C/12T).

---

## 2. Arquitetura técnica

- **Motor ASCII** (`assets/ascii.js`): desenha a cena num canvas de baixa resolução
  (320×90 × supersampling 2), lê os pixels, converte luminância em glifos de uma rampa
  e pinta cada célula com cor da paleta + bloom aditivo em duas passadas.
  Otimização importante: glifos agrupados por cor (um `fillStyle` por faixa de cor em
  vez de um por célula). Custo medido: ~42–44 ms por quadro com ~16 mil glifos.
- **Shell compartilhado** (`assets/scene.js`): monta câmera (deriva/zoom/rotação),
  camada ambiente, narração, cartão de capítulo e a timeline GSAP.
- **Timeline determinística**: a animação do canvas é dirigida por um proxy `st.t`
  tweenado pelo GSAP (`fromTo`), de modo que qualquer instante pode ser buscado.
- **Composições** (`compositions/*.html`): cada capítulo é uma `<template>` com
  `data-composition-id` igual ao id do host e de `window.__timelines[id]`.
- **Filme** (`index.html`): host das 9 sub-composições (`data-composition-src`) +
  a trilha (`assets/music.m4a`), duração 900 s.

Durações dos capítulos (somam 900 s):
boot 80 · cancelled 120 · meltdown 130 · hauntology 120 · ontology 110 ·
accelerate 110 · acid 120 · outside 70 · coda 40.

---

## 3. Versões e o que cada uma trouxe

| versão | conteúdo | render |
|---|---|---|
| v1 | primeira montagem completa | 21m58s |
| v2 | "camada viva": câmera com deriva/zoom/rotação, poeira, varredura, fluxo de glifos; motor com agrupamento de cor; áudio AAC; NVENC; 6 workers | 18m26s |
| v3 | "mundo" ASCII de quadro inteiro (relevo em parallax, maré de glifos, estratos de nuvem, faixa ondulante, fluxos mais rápidos) + câmera com o dobro da amplitude | 23m07s |
| v4 | **correção da captura**: cada capítulo renderizado como composição raiz e montado com ffmpeg | 9 renders sequenciais + montagem |

Observação: a v3 foi uma tentativa frustrada — o MP4 final era idêntico à v2 em 8 dos
9 capítulos, embora o preview animasse. A v4 resolveu.

---

## 4. O problema central: "o filme ficou estático"

### 4.1 Sintomas relatados
Depois da v2: "acrescentou mais animações no início mas ainda mantém a maior parte do
filme sem animação, apenas com fundo escuro". O preview (`_dev/...?t=`) das mesmas cenas
animava normalmente.

### 4.2 Como medimos
Métrica simples e reprodutível (`tools/check_motion.py`):
decodificar uma janela de 6 s em 480×270 cinza, calcular a diferença média absoluta
entre quadros consecutivos e a porcentagem de quadros com movimento acima de um limiar.

Referência: um vídeo animado dá ~100%; um vídeo congelado dá ~0–8%.

Também usamos: comparação pixel a pixel entre versões no mesmo instante, brilho médio
por quadro, `ffprobe` para formato/duração e MD5 para conferir cópias.

### 4.3 Hipóteses testadas (e o que cada teste mostrou)

| # | Hipótese | Teste | Resultado |
|---|---|---|---|
| 1 | Codificação H.264 de trechos quase estáticos esconde o movimento | medir quadros únicos por janela | alguns capítulos tinham runs de 120–160 quadros repetidos |
| 2 | Cache de composição | alterar comentário no HTML das composições; tocar `index.html`; copiar o projeto para uma pasta limpa | nenhuma mudança no MP4 |
| 3 | Cache de asset (`scene.js`/`ascii.js`) | trocar a curva de cor e o piso do motor; `ss=2`→`1` | nenhuma mudança no MP4 |
| 4 | Contenção de CPU/GPU | `--workers 1` vs `6`; `--fps 15` vs `30` | resultados idênticos (determinístico) |
| 5 | Desenho ambiente não executando | retângulo branco sólido no início de `ambient()` | não apareceu no MP4 |
| 6 | `draw()` não executando | retângulo branco no fim de `draw()` | não apareceu no MP4 |
| 7 | Atualizações DOM são capturadas? | div colorida (vermelho/azul) controlada pela timeline | apareceu, mas **não mudava de cor** |
| 8 | A página carrega o código atual? | pintar `document.body` de vermelho no `mount()` | o renderer reportou `reference_background: rgb(255,0,0)` — carrega |
| 9 | Sub-composições aninhadas | renderizar **um capítulo como composição raiz** (`-c compositions/03_hauntology.html`) | **brilho 5,09 (igual ao preview) e 100% dos quadros com movimento** |

Confirmação da hipótese 9 num segundo capítulo (`01_cancelled`): 100% de movimento,
brilho 3,72 contra 1,40 no filme montado.

Um teste auxiliar útil: com o projeto limpo, um marcador branco no início do wrapper da
câmera também não apareceu, indicando que o problema acontece antes do desenho chegar à
tela capturada.

### 4.4 Causa raiz
**A captura de tela do HyperFrames congela quando o filme é montado como várias
sub-composições aninhadas.** A página é carregada e o código atual até é lido (o
`reference_background` refletiu uma mudança de DOM feita em `mount()`), mas o quadro
capturado não acompanha a animação do canvas nem atualizações de DOM dirigidas pela
timeline: longos trechos saem repetidos, com o primeiro quadro de cada trecho. Por isso
v2 e v3 saíam idênticos em 8 capítulos e o "filme escuro" parecia estático.

A hipótese inicial de que era só compressão H.264 estava **errada**; a codificação só
tornava o sintoma mais visível.

### 4.5 Solução
Renderizar cada capítulo isoladamente, como composição raiz, e montar com ffmpeg:

```powershell
# 9 renders, em sequência
foreach($ch in @("00_boot","01_cancelled",...,"08_coda")) {
  npx hyperframes render --quality looks --gpu --workers 6 `
    -c "compositions/$ch.html" -o "renders/chap_$ch.mp4"
}

# montagem (tools/assemble.py)
ffmpeg -f concat -safe 0 -i concat_list.txt -c copy joined.mp4
ffmpeg -i joined.mp4 -i assets/music.m4a -map 0:v:0 -map 1:a:0 `
       -c:v copy -c:a copy -shortest acid_meltdown_v4.mp4
```

### 4.6 Verificação final (v4)

| capítulo | v3 (antes) | v4 (depois) |
|---|---|---|
| boot | 100% | 100% |
| cancelled | 0% | **100%** |
| meltdown | 5,6% | **100%** |
| hauntology | 7,8% | **100%** |
| ontology | 3,4% | **100%** |
| accelerate | 0% | **100%** |
| acid | 0% | **100%** |
| outside | 0% | **100%** |
| coda | 100% | 100% |

Brilho médio: 3–10× maior nos capítulos escuros (acid 1,01→9,80; ontology 0,51→8,40).

`ffprobe` do arquivo final: 900,000 s · 1920×1080 · 30 fps · H.264 + AAC 48 kHz estéreo.

---

## 5. Performance

- Áudio: converter o WAV master para AAC 320k reduziu o estágio de áudio de
  **5m19s para 1m53s**.
- Codificação: NVENC (`--gpu`) na RTX 4060.
- Captura: 6 workers (um Chrome por worker, ~256 MB cada).
- Motor: agrupamento de glifos por cor; ~42–44 ms/quadro em cena densa.
- Benchmarks de captura: capítulo de 10 s com 6 workers ≈ 68 s (≈6,8 s de render por
  segundo de vídeo). O filme inteiro em 9 capítulos ≈ 100 min.
- O gargalo é a captura no Chrome, não o ffmpeg.

---

## 6. Direção visual: o que fez diferença

- **Referências**: reels baixados em `<pasta de produção compartilhada>\instagram` (10 vídeos
  verticais 720×1280 / 720×720, 30 fps). Linguagem observada: ASCII denso de quadro
  inteiro, sujeito grande se movendo, paleta restrita.
- **Pesquisa do usuário** (`<pasta de produção compartilhada>\pesquisa`): demos generativas em
  WebGL de nuvens de pontos e linhas (tulip, pinkblue, botanical) com ruído de fluxo
  animando cada ponto. Técnica reaproveitável: milhares de pontos densos convertidos
  em glifos pelo motor.
- **Busca no GitHub** (tópicos `ascii-animation`, `ascii-video`, `ascii-art`):
  glyphcast, ascii-deepsea, Glyphore, ASCII-Video, ASCILINE, charAnimePlayer,
  gemini-py. Padrão comum: grade densa + sujeito móvel + export para vídeo.
- **No motor**: camada "mundo" (relevo em parallax, maré de glifos, estratos de nuvem,
  faixa ondulante, fluxos de glifos em várias velocidades) e câmera com deriva, zoom
  respirando e leve rotação.

---

## 7. Armadilhas do ambiente (custaram tempo)

1. **Caminho UNC** (`\\192.168...`) não funciona com Node/npx: todo build fica na pasta
   local em `%TEMP%\asciifilm`.
2. **PowerShell + Python inline** quebra com aspas complexas. Solução: escrever scripts
   `.py` em arquivo e executar (`tools/*.py`).
3. **Chrome headless**: com `--disable-gpu` o canvas não é capturado em previews;
   omitir a flag. `--virtual-time-budget` ajuda a estabilizar screenshots.
4. **GSAP**: usar `fromTo`; nunca tweenar `display`/`visibility`/`autoAlpha`; após
   adicionar tweens depois do mount, forçar `progress(0)` e depois `progress(p)`.
5. **Sempre validar o MP4 final**, nunca só o preview. O preview usa a página direto
   (caminho diferente do render).
6. **O renderer pode reportar `reference_background` do DOM mesmo com o canvas
   congelado** — não use isso como prova de que a imagem está correta.

---

## 8. Checklist para as próximas obras

- [ ] Estruturar o filme em capítulos independentes desde o início.
- [ ] Renderizar cada capítulo com `-c` e montar com ffmpeg (nunca o filme aninhado).
- [ ] Medir movimento com `tools/check_motion.py` em pelo menos uma janela por capítulo.
- [ ] Conferir brilho médio por quadro (filme escuro demais lê como "parado").
- [ ] `ffprobe` no final (duração, resolução, fps, codecs).
- [ ] Copiar para o share e conferir com MD5.
- [ ] Guardar v1…vN com nomes claros; a principal é sempre `acid_meltdown.mp4`-style.

---

## 9. Ferramentas do projeto

- `tools/dev.py` — páginas de preview em `_dev/` a partir das composições.
- `tools/check_motion.py` — métrica de movimento por capítulo.
- `tools/assemble.py` — concatena os capítulos + muxa a trilha.
- `tools/insta_sheet.py` — contact sheets dos reels de referência.
- `assets/ascii.js`, `assets/scene.js`, `assets/kit.js` — motor, shell e helpers.
- `music/gen.py` — gerador da trilha.

## 10. Inventário entregue no share

`acid_meltdown.mp4` (v4, principal) · `acid_meltdown_v1..v3.mp4` (histórico) ·
`acid_meltdown_trilha.wav` · `DELIVERY.md` · `README.md` · `SCRIPT.md` · `STATUS.md` ·
`DOCUMENTACAO.md` · pastas `instagram/` (referências) e `pesquisa/`.
