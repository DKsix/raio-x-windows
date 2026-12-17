"""Abre o Raio-X: sobe o servidor local e mostra a janela.

A janela é o Microsoft Edge em "modo aplicativo" (sem barra de endereço), que já vem no
Windows 10 e 11. Se o Edge não for encontrado, abre no navegador padrão.
O app fecha sozinho quando a janela é fechada.
"""

import argparse
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

from . import VERSAO, dados, util
from .servidor import ASSINATURA, Estado, criar_servidor

PORTA_PADRAO = 47120


def _achar_edge():
    if not util.IS_WIN:
        return None
    candidatos = []
    for var in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            candidatos.append(os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"))
    try:
        import winreg
        for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(raiz, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe") as k:
                    candidatos.insert(0, winreg.QueryValue(k, None))
            except OSError:
                pass
    except ImportError:
        pass
    for c in candidatos:
        if c and os.path.isfile(c):
            return c
    return None


def _ja_aberto(porta):
    """Se o Raio-X já está aberto, pede uma janela nova para ele e devolve True."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/oi" % porta, timeout=1.5) as r:
            if json.loads(r.read().decode("utf-8")).get("app") != ASSINATURA:
                return False
        pedido = urllib.request.Request("http://127.0.0.1:%d/api/janela" % porta, data=b"{}",
                                        headers={"Content-Type": "application/json"})
        urllib.request.urlopen(pedido, timeout=3).read()
        return True
    except Exception:
        return False


class Janela:
    def __init__(self, url, estado, encerrar):
        self.url = url
        self.estado = estado
        self.encerrar = encerrar
        self.edge = _achar_edge()
        self.processo = None

    def abrir(self):
        if self.edge:
            perfil = os.path.join(dados.pasta_do_app(), "janela")
            args = [self.edge, "--app=" + self.url, "--user-data-dir=" + perfil, "--no-first-run",
                    "--no-default-browser-check", "--disable-features=Translate",
                    "--window-size=1280,860"]
            try:
                proc = subprocess.Popen(args)
                if self.processo is None:
                    self.processo = proc
                    threading.Thread(target=self._vigiar, daemon=True).start()
                return
            except OSError:
                dados.registrar("Não consegui abrir o Edge", erro=True)
        webbrowser.open(self.url)

    def _vigiar(self):
        self.processo.wait()
        # O Edge às vezes passa a janela para outro processo; espera o sinal da página parar.
        time.sleep(4)
        if time.time() - self.estado.ultimo_sinal > 20:
            self.encerrar.set()


def _vigia_de_sinal(estado, encerrar):
    """Fecha o app quando a janela some (a página avisa ao fechar e manda sinal a cada 15 s)."""
    while not encerrar.wait(2):
        agora = time.time()
        if estado.tchau_em and agora - estado.tchau_em > 6 and estado.ultimo_sinal < estado.tchau_em:
            encerrar.set()
        elif agora - estado.ultimo_sinal > 10 * 60:
            encerrar.set()


def _autoteste():
    """Usado na compilação: sobe o servidor, analisa a pasta do app e procura duplicados."""
    import tempfile
    os.environ.setdefault("RAIOX_DADOS", tempfile.mkdtemp(prefix="raiox-teste-"))
    estado = Estado()
    srv = criar_servidor(estado, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % srv.server_address[1]

    def get(rota):
        with urllib.request.urlopen(base + rota, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def post(rota, corpo):
        req = urllib.request.Request(base + rota, data=json.dumps(corpo).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    assert get("/api/oi")["app"] == ASSINATURA
    assert get("/api/discos")["discos"], "nenhum disco encontrado"
    alvo = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    post("/api/analisar", {"caminho": alvo})
    for _ in range(600):
        if get("/api/estado")["analise"]["estado"] != "analisando":
            break
        time.sleep(0.2)
    assert get("/api/estado")["analise"]["estado"] == "pronta"
    raiz = get("/api/pasta?id=0")
    assert raiz["arquivos"] > 0 and raiz["tamanho"] > 0
    get("/api/maiores?id=0")
    get("/api/tipos?id=0")
    for modo in ("rapido", "conteudo"):
        post("/api/duplicados", {"modo": modo, "minimo": 1})
        for _ in range(600):
            if get("/api/duplicados")["progresso"]["estado"] != "buscando":
                break
            time.sleep(0.2)
        assert get("/api/duplicados")["progresso"]["estado"] == "pronta"
    with urllib.request.urlopen(base + "/", timeout=10) as r:
        assert b"Raio-X" in r.read()
    srv.shutdown()
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="RaioX", description="Raio-X %s: vê o que ocupa o disco, sem mexer em nada." % VERSAO)
    p.add_argument("--sem-janela", action="store_true", help="só sobe o servidor e mostra o endereço")
    p.add_argument("--porta", type=int, default=PORTA_PADRAO)
    p.add_argument("--autoteste", action="store_true", help="teste rápido usado na compilação")
    args = p.parse_args(argv)

    if args.autoteste:
        try:
            sys.exit(_autoteste())
        except Exception:
            import traceback
            msg = traceback.format_exc()
            if sys.stderr:
                sys.stderr.write(msg)
            sys.exit(1)

    if not args.sem_janela and _ja_aberto(args.porta):
        return

    estado = Estado()
    try:
        srv = criar_servidor(estado, args.porta)
    except OSError:
        srv = criar_servidor(estado, 0)  # porta ocupada por outro programa
    url = "http://127.0.0.1:%d/" % srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True, name="servidor").start()
    dados.registrar("Raio-X %s aberto em %s" % (VERSAO, url))

    encerrar = threading.Event()
    if args.sem_janela:
        if sys.stdout:
            print("Raio-X rodando em", url, "(Ctrl+C para sair)")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
    else:
        janela = Janela(url, estado, encerrar)
        estado.abrir_janela = janela.abrir
        estado.ultimo_sinal = time.time()
        janela.abrir()
        threading.Thread(target=_vigia_de_sinal, args=(estado, encerrar), daemon=True).start()
        try:
            encerrar.wait()
        except KeyboardInterrupt:
            pass
    estado.cancelar_analise.set()
    estado.cancelar_dup.set()
    srv.shutdown()
    dados.registrar("Raio-X fechado")
