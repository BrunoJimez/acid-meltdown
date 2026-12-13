# STATUS — ACID MELTDOWN (13/12/2026)

**Estado: entregue.** `acid_meltdown.mp4` (v4) no share, 15:00, 1920×1080, 30 fps,
H.264 + AAC 48 kHz, 1,68 GB.

O processo completo de investigação e a solução estão em **[DOCUMENTACAO.md](DOCUMENTACAO.md)**.

Resumo: o filme montado (9 sub-composições aninhadas) congelava a captura de tela.
Renderizando cada capítulo como composição raiz (`-c compositions/NN.html`) e montando
com ffmpeg, todos os 9 capítulos passaram a 100% de quadros com movimento (antes 0–8%
em 7 deles), com brilho de 3–10× maior.

Versões no share: `acid_meltdown.mp4` (v4, principal), `acid_meltdown_v1.mp4`,
`acid_meltdown_v2.mp4`, `acid_meltdown_v3.mp4` (tentativa com congelamentos).
