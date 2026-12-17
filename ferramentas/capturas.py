"""Tira os prints do README com o app rodando (usado no GitHub Actions, no Windows).

Uso: python ferramentas/capturas.py URL_DO_APP PASTA_ANALISADA PASTA_DOS_PRINTS
Precisa: pip install playwright (usa o Edge que já vem no Windows).
"""

import os
import sys

from playwright.sync_api import sync_playwright

url, alvo, saida = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(saida, exist_ok=True)
erros = []

with sync_playwright() as p:
    canal = "msedge" if os.name == "nt" else None
    nav = p.chromium.launch(channel=canal) if canal else p.chromium.launch()
    pg = nav.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5)
    pg.on("pageerror", lambda e: erros.append(str(e)))
    pg.goto(url)
    pg.wait_for_timeout(1500)
    pg.screenshot(path=os.path.join(saida, "inicio.png"))
    pg.evaluate("c => analisar(c)", alvo)
    pg.wait_for_selector(".cabecalho-pasta", timeout=120000)
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(saida, "navegar.png"))
    pg.locator(".linha.clicavel").first.click()
    pg.wait_for_timeout(600)
    pg.locator(".linha.clicavel").first.click()
    pg.wait_for_timeout(600)
    pg.locator('[data-modo="mapa"]').click()
    pg.wait_for_timeout(800)
    pg.screenshot(path=os.path.join(saida, "mapa.png"))
    pg.evaluate("() => ir('maiores', {pasta: 0, cat: ''})")
    pg.wait_for_timeout(1000)
    pg.screenshot(path=os.path.join(saida, "maiores.png"))
    pg.evaluate("() => ir('duplicados', {dupNova: true})")
    pg.wait_for_timeout(800)
    pg.screenshot(path=os.path.join(saida, "duplicados-opcoes.png"))
    pg.locator('[data-acao="dup-buscar"]').click()
    pg.wait_for_selector(".resumo-cartoes", timeout=120000)
    pg.wait_for_timeout(800)
    pg.screenshot(path=os.path.join(saida, "duplicados.png"))
    pg.evaluate("() => ir('tipos', {pasta: 0})")
    pg.wait_for_timeout(1000)
    pg.screenshot(path=os.path.join(saida, "tipos.png"))
    nav.close()

if erros:
    print("Erros na página:", erros)
    sys.exit(1)
print("Prints salvos em", saida)
