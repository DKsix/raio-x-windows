"""Percorre uma pasta (ou um disco inteiro) e guarda o tamanho de tudo.

Só lê a listagem das pastas. Não abre, não altera e não apaga nenhum arquivo.

Os dados ficam em listas compactas (array) para aguentar HDs com milhões de arquivos.
As pastas são percorridas em profundidade, então os arquivos de qualquer pasta, incluindo
as subpastas, ficam numa faixa contínua: f_inicio[pasta] até f_inicio[pasta] + d_arquivos[pasta].
"""

import heapq
import os
import time
from array import array

from . import util

CAMPOS = ["raiz", "raizes", "inicio", "fim", "disco", "erros", "sem_acesso",
          "d_nome", "d_pai", "d_filhos", "d_inicio", "d_qtd", "d_tamanho", "d_arquivos", "d_mtime",
          "f_nome", "f_pasta", "f_tamanho", "f_mtime"]


def separar_raizes(caminhos):
    """Tira da lista o disco repetido ou que já está dentro de outro.

    Sem isso cada arquivo apareceria duas vezes e pareceria ter uma cópia.
    """
    raizes = [util.normalizar_raiz(c) for c in caminhos if str(c or "").strip()]
    reais = [os.path.normcase(os.path.realpath(r)) for r in raizes]

    def cobre(i, j):  # o disco i já inclui o disco j
        try:
            if os.path.samefile(raizes[i], raizes[j]):
                return i < j
            return os.path.commonpath([reais[i], reais[j]]) == reais[i]
        except (OSError, ValueError):  # discos diferentes no Windows
            return False

    return [r for j, r in enumerate(raizes)
            if not any(i != j and cobre(i, j) for i in range(len(raizes)))]


class Analise:
    def __init__(self, raiz, raizes=None):
        # Com vários discos, a pasta 0 é só um agrupador e cada disco é uma subpasta dela.
        self.raizes = list(raizes) if raizes and len(raizes) > 1 else []
        self.raiz = " + ".join(self.raizes) if self.raizes else util.normalizar_raiz(raiz)
        self.estado = "nova"  # nova | analisando | pronta | cancelada | erro
        self.inicio = None
        self.fim = None
        self.disco = None
        self.erros = 0
        self.sem_acesso = []
        self.atual = ""
        self.bytes_lidos = 0
        # pastas
        self.d_nome = []
        self.d_pai = array("i")
        self.d_filhos = []
        self.d_inicio = array("Q")    # primeiro arquivo da pasta
        self.d_qtd = array("I")       # arquivos direto na pasta
        self.d_tamanho = array("Q")   # tamanho total, com subpastas
        self.d_arquivos = array("Q")  # arquivos no total, com subpastas
        self.d_mtime = array("d")     # arquivo mais recente lá dentro
        # arquivos
        self.f_nome = []
        self.f_pasta = array("I")
        self.f_tamanho = array("Q")
        self.f_mtime = array("d")
        self._cache_tipos = {}

    # ------------------------------------------------------------ salvar / abrir

    def para_salvar(self):
        return {c: getattr(self, c) for c in CAMPOS}

    @classmethod
    def de_salvo(cls, dados):
        raizes = dados.get("raizes") or []  # análises da versão 1.0 não têm
        a = cls(dados["raiz"], raizes)
        for c in CAMPOS:
            if c != "raizes":
                setattr(a, c, dados[c])
        a.estado = "pronta"
        return a

    # ------------------------------------------------------------ varredura

    def _nova_pasta(self, nome, pai):
        i = len(self.d_nome)
        self.d_nome.append(nome)
        self.d_pai.append(pai)
        self.d_filhos.append([])
        self.d_inicio.append(0)
        self.d_qtd.append(0)
        self.d_tamanho.append(0)
        self.d_arquivos.append(0)
        self.d_mtime.append(0.0)
        if pai >= 0:
            self.d_filhos[pai].append(i)
        return i

    def executar(self, cancelar):
        self.estado = "analisando"
        self.inicio = time.time()
        self.disco = None if self.raizes else util.uso_do_disco(self.raiz)
        self._nova_pasta(self.raiz, -1)
        if self.raizes:
            discos = [(self._nova_pasta(r, 0), util.to_os(r)) for r in self.raizes]
            pilha = discos[::-1]
        else:
            pilha = [(0, util.to_os(self.raiz))]
        while pilha:
            if cancelar.is_set():
                self.estado = "cancelada"
                return
            idx, caminho = pilha.pop()
            self.atual = caminho
            arquivos = []
            subpastas = []
            try:
                with os.scandir(caminho) as it:
                    for e in it:
                        try:
                            if util.eh_link(e):
                                continue
                            if e.is_dir(follow_symlinks=False):
                                subpastas.append(e.name)
                            elif e.is_file(follow_symlinks=False):
                                st = e.stat(follow_symlinks=False)
                                arquivos.append((e.name, st.st_size, st.st_mtime))
                        except OSError:
                            self.erros += 1
            except OSError:
                self.erros += 1
                self.sem_acesso.append(idx)

            self.d_inicio[idx] = len(self.f_nome)
            self.d_qtd[idx] = len(arquivos)
            total = 0
            recente = 0.0
            for nome, tam, mt in arquivos:
                self.f_nome.append(nome)
                self.f_pasta.append(idx)
                self.f_tamanho.append(tam)
                self.f_mtime.append(mt)
                total += tam
                if mt > recente:
                    recente = mt
            self.d_tamanho[idx] = total
            self.d_arquivos[idx] = len(arquivos)
            self.d_mtime[idx] = recente
            self.bytes_lidos += total
            for nome in subpastas:
                filho = self._nova_pasta(nome, idx)
                pilha.append((filho, os.path.join(caminho, nome)))

        # Soma de baixo para cima: toda subpasta tem número maior que a pasta de cima.
        for i in range(len(self.d_nome) - 1, 0, -1):
            p = self.d_pai[i]
            self.d_tamanho[p] += self.d_tamanho[i]
            self.d_arquivos[p] += self.d_arquivos[i]
            if self.d_mtime[i] > self.d_mtime[p]:
                self.d_mtime[p] = self.d_mtime[i]
        self.atual = ""
        self.fim = time.time()
        self.estado = "pronta"

    # ------------------------------------------------------------ caminhos

    def caminho_pasta(self, i):
        partes = []
        while i > 0:
            partes.append(self.d_nome[i])
            i = self.d_pai[i]
        return os.path.join(self.raiz, *reversed(partes)) if partes else self.raiz

    def discos_das_pastas(self):
        """Para cada pasta, o número da pasta-disco onde ela está (só com vários discos)."""
        disco = array("i", [0]) * len(self.d_nome)
        for i in range(1, len(self.d_nome)):
            disco[i] = i if self.d_pai[i] == 0 else disco[self.d_pai[i]]
        return disco

    def caminho_arquivo(self, f):
        return os.path.join(self.caminho_pasta(self.f_pasta[f]), self.f_nome[f])

    def migalhas(self, i):
        trilha = []
        while i >= 0:
            trilha.append({"id": i, "nome": self.d_nome[i]})
            i = self.d_pai[i]
        return list(reversed(trilha))

    def profundidade(self, i):
        n = 0
        while i > 0:
            i = self.d_pai[i]
            n += 1
        return n

    def dentro_de(self, pasta, ancestral):
        """True se `pasta` é `ancestral` ou está dentro dela."""
        while pasta >= 0:
            if pasta == ancestral:
                return True
            pasta = self.d_pai[pasta]
        return False

    def faixa(self, i):
        s = self.d_inicio[i]
        return range(s, s + self.d_arquivos[i])

    # ------------------------------------------------------------ consultas

    def resumo(self):
        return {
            "raiz": self.raiz,
            "raizes": self.raizes,
            "estado": self.estado,
            "inicio": self.inicio,
            "fim": self.fim,
            "pastas": len(self.d_nome),
            "arquivos": len(self.f_nome),
            "bytes": self.d_tamanho[0] if (self.estado == "pronta" and self.d_tamanho) else self.bytes_lidos,
            "erros": self.erros,
            "sem_acesso": len(self.sem_acesso),
            "atual": self.atual,
            "disco": self.disco,
        }

    def item_pasta(self, i):
        return {"tipo": "pasta", "id": i, "nome": self.d_nome[i], "tamanho": self.d_tamanho[i],
                "arquivos": self.d_arquivos[i], "modificado": self.d_mtime[i] or None,
                "sem_acesso": i in self._sem_acesso_set()}

    def item_arquivo(self, f):
        nome = self.f_nome[f]
        return {"tipo": "arquivo", "id": f, "nome": nome, "tamanho": self.f_tamanho[f],
                "modificado": self.f_mtime[f] or None, "cat": util.categoria(nome)}

    def _sem_acesso_set(self):
        s = getattr(self, "_sa_set", None)
        if s is None or len(s) != len(self.sem_acesso):
            s = self._sa_set = set(self.sem_acesso)
        return s

    def pasta(self, i, limite=2000):
        itens = [self.item_pasta(c) for c in self.d_filhos[i]]
        s = self.d_inicio[i]
        itens += [self.item_arquivo(f) for f in range(s, s + self.d_qtd[i])]
        itens.sort(key=lambda x: -x["tamanho"])
        total = len(itens)
        info = {
            "id": i,
            "nome": self.d_nome[i],
            "caminho": self.caminho_pasta(i),
            "migalhas": self.migalhas(i),
            "tamanho": self.d_tamanho[i],
            "arquivos": self.d_arquivos[i],
            "subpastas": len(self.d_filhos[i]),
            "modificado": self.d_mtime[i] or None,
            "itens": itens[:limite],
            "total_itens": total,
            "tipos": self.tipos(i)["categorias"],
            "nao_contado": None,
        }
        if i == 0 and self.disco and util.eh_raiz_de_disco(self.raiz):
            falta = self.disco["usado"] - self.d_tamanho[0]
            if falta > 0:
                info["nao_contado"] = falta
        return info

    def tipos(self, i):
        if i in self._cache_tipos:
            return self._cache_tipos[i]
        por_ext = {}
        nomes = self.f_nome
        tams = self.f_tamanho
        for f in self.faixa(i):
            ext = util.extensao(nomes[f])
            r = por_ext.get(ext)
            if r is None:
                por_ext[ext] = [tams[f], 1]
            else:
                r[0] += tams[f]
                r[1] += 1
        por_cat = {}
        for ext, (tam, qtd) in por_ext.items():
            cat = util.EXT_CAT.get(ext, "outros")
            r = por_cat.setdefault(cat, [0, 0])
            r[0] += tam
            r[1] += qtd
        categorias = [{"id": c, "tamanho": v[0], "quantidade": v[1]} for c, v in por_cat.items()]
        categorias.sort(key=lambda x: -x["tamanho"])
        extensoes = [{"ext": e or "(sem extensão)", "cat": util.EXT_CAT.get(e, "outros"),
                      "tamanho": v[0], "quantidade": v[1]} for e, v in por_ext.items()]
        extensoes.sort(key=lambda x: -x["tamanho"])
        res = {"categorias": categorias, "extensoes": extensoes[:60]}
        if len(self._cache_tipos) > 200:
            self._cache_tipos.clear()
        self._cache_tipos[i] = res
        return res

    def maiores(self, i, cat="", limite=300, minimo=0):
        tams = self.f_tamanho
        nomes = self.f_nome
        faixa = self.faixa(i)
        if cat:
            candidatos = (f for f in faixa if tams[f] >= minimo and util.categoria(nomes[f]) == cat)
        else:
            candidatos = (f for f in faixa if tams[f] >= minimo)
        top = heapq.nlargest(limite, candidatos, key=tams.__getitem__)
        saida = []
        for f in top:
            it = self.item_arquivo(f)
            it["pasta_id"] = self.f_pasta[f]
            it["pasta"] = self.caminho_pasta(self.f_pasta[f])
            saida.append(it)
        return saida

    def buscar(self, termo, limite=500):
        termo = termo.casefold().strip()
        if not termo:
            return {"itens": [], "total_pastas": 0, "total_arquivos": 0}
        saida = []
        for i, nome in enumerate(self.d_nome):
            if i and termo in nome.casefold():
                saida.append(dict(self.item_pasta(i), caminho=self.caminho_pasta(i)))
        saida.sort(key=lambda x: -x["tamanho"])
        saida = saida[:limite]
        achados = []
        for f, nome in enumerate(self.f_nome):
            if termo in nome.casefold():
                achados.append(f)
        achados.sort(key=lambda f: -self.f_tamanho[f])
        for f in achados[:limite]:
            it = self.item_arquivo(f)
            it["pasta_id"] = self.f_pasta[f]
            it["pasta"] = self.caminho_pasta(self.f_pasta[f])
            saida.append(it)
        return {"itens": saida, "total_pastas": sum(1 for x in saida if x["tipo"] == "pasta"),
                "total_arquivos": len(achados)}
