# Casa NAAY — site do tour por rolagem

Site estático (HTML, CSS e JS num único `index.html`, sem build). A rolagem controla o filme da casa e o do condomínio.

## Estrutura

- `index.html` — página inteira. Textos e dados ficam no objeto `CONTENT` no início do script.
- `film.json` + `frames/{d,m}/` — filme da casa (quadros WebP; `d` = paisagem, `m` = retrato).
- `condo.json` + `frames_condo/{d,m}/` — filme do condomínio (paralaxe 2.5D a partir das fotos).
- `img/quartos/` — fotos dos carrosséis dos quartos.
- `build_frames.py`, `build_condo.py` — scripts que geraram os quadros (referência; não são necessários para servir o site).

## Rodar localmente

Precisa de um servidor HTTP (o `fetch` dos JSON não funciona via `file://`):

```bash
python -m http.server 8765
# abrir http://127.0.0.1:8765/
```

## Pendências

- `CONTENT.bookingUrl` vazio: o botão Reservar ainda só leva à seção de reserva.
- Deploy futuro na Vercel com domínio próprio (projeto estático, sem configuração extra).
