"""A ÚNICA parte do Raio-X que grava algo no computador.

Grava só dentro da pasta do próprio app (%LOCALAPPDATA%\\RaioX no Windows):
  - análises salvas, para abrir de novo sem esperar;
  - memória das amostras de conteúdo (acelera a busca de duplicados);
  - um registro de erros.

Toda gravação passa por _dentro_da_pasta_do_app(), que recusa qualquer caminho fora dela.
O teste tests/test_somente_leitura.py garante que nenhum outro arquivo do app grava nada.
"""

import hashlib
import json
import os
import pickle
import sqlite3
import threading
import time
import traceback


def pasta_do_app():
    base = os.environ.get("RAIOX_DADOS")
    if not base:
        if os.name == "nt":
            base = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "RaioX")
        else:
            base = os.path.join(os.path.expanduser("~"), ".raiox")
    os.makedirs(base, exist_ok=True)
    return base


def _dentro_da_pasta_do_app(caminho):
    base = os.path.realpath(pasta_do_app())
    alvo = os.path.realpath(caminho)
    if os.path.commonpath([base, alvo]) != base:
        raise PermissionError("O Raio-X só grava na pasta dele (%s). Recusado: %s" % (base, alvo))
    return alvo


def _gravar(caminho, conteudo):
    alvo = _dentro_da_pasta_do_app(caminho)
    temp = alvo + ".tmp"
    with open(temp, "wb") as f:
        f.write(conteudo)
    os.replace(temp, alvo)


# ---------------------------------------------------------------- análises salvas

def _chave(raiz):
    r = raiz.lower() if os.name == "nt" else raiz
    return hashlib.sha1(r.encode("utf-8")).hexdigest()[:16]


def _pasta_analises():
    p = os.path.join(pasta_do_app(), "analises")
    _dentro_da_pasta_do_app(p)
    os.makedirs(p, exist_ok=True)
    return p


def _indice():
    p = os.path.join(_pasta_analises(), "indice.json")
    try:
        with open(p, "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError):
        return {}


def salvar_analise(analise):
    chave = _chave(analise.raiz)
    _gravar(os.path.join(_pasta_analises(), chave + ".pkl"),
            pickle.dumps(analise.para_salvar(), protocol=pickle.HIGHEST_PROTOCOL))
    indice = _indice()
    indice[chave] = {
        "raiz": analise.raiz,
        "raizes": analise.raizes,
        "data": analise.fim or time.time(),
        "bytes": analise.d_tamanho[0] if analise.d_tamanho else 0,
        "arquivos": len(analise.f_nome),
    }
    _gravar(os.path.join(_pasta_analises(), "indice.json"),
            json.dumps(indice, ensure_ascii=False, indent=1).encode("utf-8"))


def carregar_analise(raiz):
    p = os.path.join(_pasta_analises(), _chave(raiz) + ".pkl")
    with open(p, "rb") as f:
        return pickle.loads(f.read())


def listar_analises():
    itens = []
    for chave, info in _indice().items():
        if os.path.exists(os.path.join(_pasta_analises(), chave + ".pkl")):
            itens.append(info)
    itens.sort(key=lambda x: -x.get("data", 0))
    return itens


# ---------------------------------------------------------------- memória das amostras

class MemoriaAmostras:
    """Guarda a impressão digital de cada arquivo já conferido (caminho + tamanho + data).

    Se o arquivo não mudou, na próxima busca de duplicados ele não precisa ser lido de novo.
    """

    def __init__(self):
        caminho = _dentro_da_pasta_do_app(os.path.join(pasta_do_app(), "amostras.sqlite"))
        self.db = sqlite3.connect(caminho)
        self.db.execute("CREATE TABLE IF NOT EXISTS a (caminho TEXT PRIMARY KEY, tamanho INTEGER,"
                        " mtime REAL, digital BLOB)")
        self.pendentes = 0

    def pegar(self, caminho, tamanho, mtime):
        linha = self.db.execute("SELECT tamanho, mtime, digital FROM a WHERE caminho=?",
                                (caminho,)).fetchone()
        if linha and linha[0] == tamanho and abs(linha[1] - mtime) < 0.001:
            return linha[2]
        return None

    def guardar(self, caminho, tamanho, mtime, digital):
        self.db.execute("INSERT OR REPLACE INTO a VALUES (?,?,?,?)", (caminho, tamanho, mtime, digital))
        self.pendentes += 1
        if self.pendentes >= 500:
            self.db.commit()
            self.pendentes = 0

    def fechar(self):
        try:
            self.db.commit()
            self.db.close()
        except sqlite3.Error:
            pass


# ---------------------------------------------------------------- registro

_trava_log = threading.Lock()


def registrar(msg, erro=False):
    try:
        linha = time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n"
        if erro:
            linha += traceback.format_exc() + "\n"
        caminho = _dentro_da_pasta_do_app(os.path.join(pasta_do_app(), "raiox.log"))
        with _trava_log:
            if os.path.exists(caminho) and os.path.getsize(caminho) > 2_000_000:
                os.replace(caminho, caminho + ".antigo")
            with open(caminho, "a", encoding="utf-8") as f:
                f.write(linha)
    except Exception:
        pass
