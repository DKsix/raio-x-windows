"""Servidor local do Raio-X (só 127.0.0.1, ninguém da rede acessa).

Não existe nenhuma rota para apagar, mover, renomear ou copiar arquivo. As únicas ações são:
analisar (ler), procurar duplicados (ler) e "Mostrar no Explorer" (abre uma janela do Explorer).
"""

import json
import mimetypes
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import NOME, VERSAO, dados, util
from .analise import Analise, separar_raizes
from .duplicados import BuscaDuplicados

PASTA_WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
ASSINATURA = "raiox-somente-leitura"


class Erro(Exception):
    def __init__(self, msg, codigo=400):
        super().__init__(msg)
        self.codigo = codigo


class Estado:
    def __init__(self):
        self.trava = threading.Lock()
        self.analise = None
        self.cancelar_analise = threading.Event()
        self.dup = None
        self.cancelar_dup = threading.Event()
        self.ultimo_sinal = time.time()
        self.tchau_em = None
        self.abrir_janela = None  # função colocada pelo app

    # ------------------------------------------------------------ análise

    def iniciar_analise(self, caminho, caminhos=None):
        if caminhos:
            raizes = [util.normalizar_raiz(str(c)) for c in caminhos if str(c).strip()]
        else:
            raizes = [util.normalizar_raiz(caminho)] if caminho else []
        if not raizes:
            raise Erro("Escolha uma pasta ou um disco.")
        for r in raizes:
            if not os.path.isdir(util.to_os(r)):
                raise Erro("Não encontrei essa pasta: %s" % r)
        if len(raizes) > 1:
            raizes = separar_raizes(raizes)
            if len(raizes) < 2:
                raise Erro("Esses itens são o mesmo lugar (um está dentro do outro). "
                           "Marque discos diferentes.")
        raiz = raizes[0]
        with self.trava:
            if self.analise and self.analise.estado == "analisando":
                raise Erro("Já tem uma análise em andamento.")
            if self.dup and self.dup.estado == "buscando":
                self.cancelar_dup.set()
            self.cancelar_analise = threading.Event()
            a = Analise(raiz, raizes)
            self.analise = a
            self.dup = None
            cancelar = self.cancelar_analise

        def rodar():
            try:
                a.executar(cancelar)
                if a.estado == "pronta":
                    try:
                        dados.salvar_analise(a)
                    except Exception:
                        dados.registrar("Não consegui salvar a análise", erro=True)
            except Exception:
                dados.registrar("Erro na análise de " + a.raiz, erro=True)
                a.estado = "erro"

        threading.Thread(target=rodar, daemon=True, name="analise").start()

    def abrir_salva(self, raiz):
        with self.trava:
            if self.analise and self.analise.estado == "analisando":
                raise Erro("Espere a análise atual terminar (ou cancele).")
        try:
            a = Analise.de_salvo(dados.carregar_analise(raiz))
        except Exception:
            dados.registrar("Não consegui abrir a análise salva de " + raiz, erro=True)
            raise Erro("Não consegui abrir essa análise. Faça uma nova.")
        with self.trava:
            self.analise = a
            self.dup = None

    def pronta(self):
        a = self.analise
        if not a or a.estado != "pronta":
            raise Erro("Nenhuma análise pronta ainda.", 409)
        return a

    # ------------------------------------------------------------ duplicados

    def iniciar_dup(self, modo, minimo, so_entre_discos=False):
        a = self.pronta()
        with self.trava:
            if self.dup and self.dup.estado == "buscando":
                self.cancelar_dup.set()
            self.cancelar_dup = threading.Event()
            d = BuscaDuplicados(a, modo, minimo, so_entre_discos=so_entre_discos)
            self.dup = d
            cancelar = self.cancelar_dup
        threading.Thread(target=d.executar, args=(cancelar,), daemon=True, name="duplicados").start()


def _int(q, nome, padrao=0):
    try:
        return int(q.get(nome, [padrao])[0])
    except (TypeError, ValueError):
        raise Erro("Parâmetro inválido: " + nome)


def criar_servidor(estado, porta=0):
    class Handler(BaseHTTPRequestHandler):
        server_version = "RaioX"

        def log_message(self, *args):  # janela sem console: nada de print
            pass

        # -------------------------------------------- segurança
        def _host_ok(self):
            host = (self.headers.get("Host") or "").lower()
            porta_real = self.server.server_address[1]
            return host in ("127.0.0.1:%d" % porta_real, "localhost:%d" % porta_real)

        def _responder(self, codigo, corpo, tipo="application/json; charset=utf-8", extra=None):
            if isinstance(corpo, (dict, list)):
                corpo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(corpo)

        def _corpo(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 1_000_000:
                raise Erro("Pedido grande demais.")
            bruto = self.rfile.read(n) if n else b""
            if not bruto:
                return {}
            try:
                return json.loads(bruto.decode("utf-8"))
            except ValueError:
                raise Erro("Pedido inválido.")

        def do_GET(self):
            self._tratar("GET")

        def do_POST(self):
            self._tratar("POST")

        def _tratar(self, metodo):
            if not self._host_ok():
                return self._responder(403, {"erro": "Acesso só pelo próprio computador."})
            url = urlparse(self.path)
            try:
                if metodo == "POST":
                    origem = self.headers.get("Origin")
                    porta_real = self.server.server_address[1]
                    if origem and origem.lower() not in ("http://127.0.0.1:%d" % porta_real,
                                                         "http://localhost:%d" % porta_real):
                        raise Erro("Pedido de outro site recusado.", 403)
                    tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip()
                    aceitos = ("application/json", "text/plain") if url.path in ("/api/sinal", "/api/tchau") \
                        else ("application/json",)
                    if tipo not in aceitos:
                        raise Erro("Tipo de pedido não aceito.", 415)
                    resposta = self._post(url.path, self._corpo())
                else:
                    if not url.path.startswith("/api/"):
                        return self._estatico(url.path)
                    resposta = self._get(url.path, parse_qs(url.query))
                self._responder(200, resposta)
            except Erro as e:
                self._responder(e.codigo, {"erro": str(e)})
            except Exception as e:
                dados.registrar("Erro em %s %s" % (metodo, url.path), erro=True)
                self._responder(500, {"erro": "Erro inesperado: %s" % e})

        def _estatico(self, caminho):
            if caminho in ("", "/"):
                caminho = "/index.html"
            nome = os.path.normpath(caminho.lstrip("/"))
            if nome.startswith("..") or os.path.isabs(nome):
                return self._responder(404, {"erro": "não encontrado"})
            arq = os.path.join(PASTA_WEB, nome)
            if not os.path.isfile(arq):
                return self._responder(404, {"erro": "não encontrado"})
            with open(arq, "rb") as f:
                corpo = f.read()
            tipo = mimetypes.guess_type(arq)[0] or "application/octet-stream"
            if tipo.startswith("text/") or tipo in ("application/javascript",):
                tipo += "; charset=utf-8"
            self._responder(200, corpo, tipo)

        # -------------------------------------------- leitura
        def _get(self, rota, q):
            if rota == "/api/oi":
                return {"app": ASSINATURA, "versao": VERSAO}
            if rota == "/api/estado":
                a = estado.analise
                return {
                    "app": NOME, "versao": VERSAO, "windows": util.IS_WIN,
                    "categorias": util.INFO_CATEGORIAS,
                    "analise": a.resumo() if a else None,
                    "duplicados": estado.dup.progresso() if estado.dup else None,
                }
            if rota == "/api/discos":
                return {"discos": util.discos()}
            if rota == "/api/recentes":
                return {"analises": dados.listar_analises()}
            if rota == "/api/navegar_pastas":
                caminho = q.get("caminho", [""])[0]
                try:
                    return util.subpastas(caminho)
                except OSError:
                    raise Erro("Não consegui abrir essa pasta (sem permissão ou não existe).")
            if rota == "/api/pasta":
                a = estado.pronta()
                i = _int(q, "id")
                if not 0 <= i < len(a.d_nome):
                    raise Erro("Pasta não encontrada.", 404)
                return a.pasta(i)
            if rota == "/api/maiores":
                a = estado.pronta()
                i = _int(q, "id")
                if not 0 <= i < len(a.d_nome):
                    raise Erro("Pasta não encontrada.", 404)
                cat = q.get("cat", [""])[0]
                return {"arquivos": a.maiores(i, cat=cat, limite=min(_int(q, "limite", 300), 2000)),
                        "pasta": {"id": i, "nome": a.d_nome[i], "caminho": a.caminho_pasta(i)}}
            if rota == "/api/tipos":
                a = estado.pronta()
                i = _int(q, "id")
                if not 0 <= i < len(a.d_nome):
                    raise Erro("Pasta não encontrada.", 404)
                t = a.tipos(i)
                return dict(t, pasta={"id": i, "nome": a.d_nome[i], "caminho": a.caminho_pasta(i),
                                      "tamanho": a.d_tamanho[i], "arquivos": a.d_arquivos[i]})
            if rota == "/api/buscar":
                a = estado.pronta()
                return a.buscar(q.get("q", [""])[0])
            if rota == "/api/sem_acesso":
                a = estado.pronta()
                return {"pastas": [a.caminho_pasta(i) for i in a.sem_acesso[:500]],
                        "total": len(a.sem_acesso)}
            if rota == "/api/duplicados":
                d = estado.dup
                if not d:
                    return {"progresso": None, "resultado": None}
                return {"progresso": d.progresso(), "resultado": d.resultado}
            raise Erro("Rota desconhecida.", 404)

        # -------------------------------------------- ações (nenhuma mexe em arquivo)
        def _post(self, rota, corpo):
            if rota == "/api/sinal":
                estado.ultimo_sinal = time.time()
                estado.tchau_em = None
                return {"ok": True}
            if rota == "/api/tchau":
                estado.tchau_em = time.time()
                return {"ok": True}
            if rota == "/api/janela":
                if estado.abrir_janela:
                    estado.abrir_janela()
                return {"ok": True}
            if rota == "/api/analisar":
                caminhos = corpo.get("caminhos")
                if caminhos is not None and not isinstance(caminhos, list):
                    raise Erro("Pedido inválido.")
                estado.iniciar_analise(str(corpo.get("caminho") or ""), caminhos)
                return {"ok": True}
            if rota == "/api/abrir_salva":
                estado.abrir_salva(str(corpo.get("raiz") or ""))
                return {"ok": True}
            if rota == "/api/cancelar":
                estado.cancelar_analise.set()
                estado.cancelar_dup.set()
                return {"ok": True}
            if rota == "/api/duplicados":
                modo = str(corpo.get("modo") or "rapido")
                try:
                    minimo = int(corpo.get("minimo") or 1024 * 1024)
                except (TypeError, ValueError):
                    raise Erro("Tamanho mínimo inválido.")
                estado.iniciar_dup(modo, minimo, bool(corpo.get("so_entre_discos")))
                return {"ok": True}
            if rota == "/api/mostrar":
                a = estado.pronta()
                tipo = corpo.get("tipo")
                try:
                    i = int(corpo.get("id"))
                except (TypeError, ValueError):
                    raise Erro("Item inválido.")
                if tipo == "pasta" and i == 0 and a.raizes:
                    raise Erro("Entre em um dos discos para mostrar no Explorer.")
                if tipo == "pasta" and 0 <= i < len(a.d_nome):
                    caminho, eh_pasta = a.caminho_pasta(i), True
                elif tipo == "arquivo" and 0 <= i < len(a.f_nome):
                    caminho, eh_pasta = a.caminho_arquivo(i), False
                else:
                    raise Erro("Item não encontrado.", 404)
                if not os.path.exists(util.to_os(caminho)):
                    raise Erro("Esse item não está mais lá (foi movido ou apagado depois da análise).", 410)
                util.mostrar_no_explorer(caminho, eh_pasta)
                return {"ok": True}
            raise Erro("Rota desconhecida.", 404)

    return ThreadingHTTPServer(("127.0.0.1", porta), Handler)
