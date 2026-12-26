"""Acha arquivos e pastas repetidos. Só lê; não apaga nada.

Dois modos:
  rapido   -> mesmo nome e mesmo tamanho. Instantâneo, não abre nenhum arquivo.
  conteudo -> mesmo tamanho e mesma amostra do conteúdo (início, meio e fim de cada arquivo).
              Acha também cópias renomeadas. Abre os arquivos SÓ PARA LEITURA ("rb").

Pastas repetidas: quando muitos arquivos de uma pasta têm cópia em outra pasta, as duas são
comparadas pelo tamanho que têm em comum.

Vários discos: com "só entre discos", ficam apenas os arquivos e pastas que existem em mais de
um disco. A comparação de pastas para antes de juntar um disco inteiro com outro, para continuar
mostrando o nome de cada trabalho. O app sobe pelas pastas-mãe enquanto elas continuam
parecidas, para mostrar o trabalho inteiro ("Casamento Ana") em vez de só "RAW".
"""

import hashlib
import os
import time

from . import dados, util

AMOSTRA = 64 * 1024
MAX_COPIAS_POR_GRUPO = 12
MIN_PASTA = 50 * 1024 * 1024
LIMITE_GRUPOS = 3000
LIMITE_PASTAS = 600


def digital_do_arquivo(caminho_os, tamanho):
    """Impressão digital de uma amostra do arquivo: início, meio e fim (somente leitura)."""
    h = hashlib.blake2b(digest_size=16)
    h.update(str(tamanho).encode())
    with open(caminho_os, "rb") as f:
        if tamanho <= AMOSTRA * 3:
            h.update(f.read())
        else:
            h.update(f.read(AMOSTRA))
            f.seek(tamanho // 2)
            h.update(f.read(AMOSTRA))
            f.seek(tamanho - AMOSTRA)
            h.update(f.read(AMOSTRA))
    return h.digest()


class BuscaDuplicados:
    def __init__(self, analise, modo="rapido", minimo=1024 * 1024, min_pasta=MIN_PASTA,
                 so_entre_discos=False):
        self.a = analise
        self.so_entre_discos = bool(so_entre_discos and analise.raizes)
        self.disco = analise.discos_das_pastas() if analise.raizes else None
        self.min_pasta = min_pasta
        self.modo = "conteudo" if modo == "conteudo" else "rapido"
        self.minimo = max(1, int(minimo))
        self.estado = "buscando"   # buscando | pronta | cancelada | erro
        self.fase = "Separando arquivos do mesmo tamanho"
        self.feito = 0
        self.total = 0
        self.bytes_lidos = 0
        self.inicio = time.time()
        self.fim = None
        self.erro = None
        self.sem_leitura = 0
        self.resultado = None

    def progresso(self):
        return {"estado": self.estado, "modo": self.modo, "minimo": self.minimo, "fase": self.fase,
                "feito": self.feito, "total": self.total, "bytes_lidos": self.bytes_lidos,
                "inicio": self.inicio, "fim": self.fim, "erro": self.erro,
                "so_entre_discos": self.so_entre_discos}

    # ------------------------------------------------------------ principal

    def executar(self, cancelar):
        try:
            grupos = self._grupos(cancelar)
            if grupos is None:
                self.estado = "cancelada"
                return
            self.fase = "Comparando pastas"
            pastas = self._pastas_parecidas(grupos)
            self.fase = "Organizando"
            self.resultado = self._montar(grupos, pastas)
            self.fim = time.time()
            self.estado = "pronta"
        except Exception as e:  # mostra o erro na tela em vez de travar
            dados.registrar("Erro na busca de duplicados", erro=True)
            self.erro = str(e)
            self.estado = "erro"

    def _grupos(self, cancelar):
        a = self.a
        tams = a.f_tamanho
        minimo = self.minimo
        ids = [f for f in range(len(tams)) if tams[f] >= minimo]
        ids.sort(key=tams.__getitem__)

        lotes = []
        i = 0
        n = len(ids)
        while i < n:
            j = i + 1
            t = tams[ids[i]]
            while j < n and tams[ids[j]] == t:
                j += 1
            if j - i > 1:
                lotes.append(ids[i:j])
            i = j
        del ids
        if self.so_entre_discos:  # antes de abrir arquivo: lote de um disco só não interessa
            lotes = [l for l in lotes if self._em_varios_discos(l)]

        grupos = []
        if self.modo == "rapido":
            self.fase = "Comparando nome e tamanho"
            for lote in lotes:
                por_nome = {}
                for f in lote:
                    por_nome.setdefault(a.f_nome[f].casefold(), []).append(f)
                for membros in por_nome.values():
                    if self._vale(membros):
                        grupos.append((tams[membros[0]], membros))
            return grupos

        self.fase = "Conferindo o conteúdo dos arquivos"
        self.total = sum(len(l) for l in lotes)
        memoria = dados.MemoriaAmostras()
        cache_pastas = {}
        try:
            for lote in lotes:
                por_digital = {}
                for f in lote:
                    if cancelar.is_set():
                        return None
                    pasta = a.f_pasta[f]
                    cp = cache_pastas.get(pasta)
                    if cp is None:
                        if len(cache_pastas) > 5000:
                            cache_pastas.clear()
                        cp = cache_pastas[pasta] = a.caminho_pasta(pasta)
                    caminho = os.path.join(cp, a.f_nome[f])
                    tam = tams[f]
                    mt = a.f_mtime[f]
                    dig = memoria.pegar(caminho, tam, mt)
                    if dig is None:
                        try:
                            dig = digital_do_arquivo(util.to_os(caminho), tam)
                            self.bytes_lidos += min(tam, AMOSTRA * 3)
                            memoria.guardar(caminho, tam, mt, dig)
                        except OSError:
                            self.sem_leitura += 1
                            dig = None
                    self.feito += 1
                    if dig is not None:
                        por_digital.setdefault(dig, []).append(f)
                for membros in por_digital.values():
                    if self._vale(membros):
                        grupos.append((tams[membros[0]], membros))
        finally:
            memoria.fechar()
        return grupos

    # ------------------------------------------------------------ discos

    def _em_varios_discos(self, membros):
        pasta = self.a.f_pasta
        primeiro = self.disco[pasta[membros[0]]]
        return any(self.disco[pasta[f]] != primeiro for f in membros)

    def _vale(self, membros):
        return len(membros) > 1 and (not self.so_entre_discos or self._em_varios_discos(membros))

    def _amostra_de_copias(self, membros):
        """Limita as cópias comparadas sem deixar um disco de fora."""
        if self.disco is None or len(membros) <= MAX_COPIAS_POR_GRUPO:
            return membros[:MAX_COPIAS_POR_GRUPO]
        por_disco = {}
        for f in membros:
            por_disco.setdefault(self.disco[self.a.f_pasta[f]], []).append(f)
        vez = [(n, d, f) for d, fs in por_disco.items() for n, f in enumerate(fs)]
        return [f for _, _, f in sorted(vez)[:MAX_COPIAS_POR_GRUPO]]

    # ------------------------------------------------------------ pastas

    def _pastas_parecidas(self, grupos):
        a = self.a
        pai = a.d_pai
        n = len(a.d_nome)
        prof = [0] * n
        for i in range(1, n):
            prof[i] = prof[pai[i]] + 1

        def ancestral(x, y):  # x é y ou está acima de y
            if prof[x] > prof[y]:
                return False
            while prof[y] > prof[x]:
                y = pai[y]
            return x == y

        comum = {}
        for tam, membros in grupos:
            membros = self._amostra_de_copias(membros)
            pastas = [a.f_pasta[f] for f in membros]
            for i in range(len(pastas)):
                for j in range(i + 1, len(pastas)):
                    x, y = pastas[i], pastas[j]
                    if self.so_entre_discos and self.disco[x] == self.disco[y]:
                        continue
                    while x >= 0 and y >= 0 and x != y and not ancestral(x, y) and not ancestral(y, x):
                        if self.disco is not None and (pai[x] == 0 or pai[y] == 0):
                            break  # juntar um disco inteiro esconderia o nome dos trabalhos
                        k = (x, y) if x < y else (y, x)
                        comum[k] = comum.get(k, 0) + tam
                        x = pai[x]
                        y = pai[y]

        # Par aceito: as duas pastas são, cada uma, pelo menos metade igual à outra.
        tam_d = a.d_tamanho
        aceitos = {}
        for (x, y), s in comum.items():
            tx, ty = tam_d[x], tam_d[y]
            if not tx or not ty:
                continue
            s = min(s, tx, ty)
            if s < self.min_pasta:
                continue
            px, py = s / tx, s / ty
            if min(px, py) < 0.5:
                continue
            aceitos[(x, y)] = (s, px, py)

        # Pasta-mãe que não tem quase nada além da filha (ex.: "2024" só com "Casamento Ana")
        # é só embrulho: fica a filha, que tem o nome do trabalho.
        embrulhos = set()
        for (x, y) in aceitos:
            px_, py_ = pai[x], pai[y]
            if px_ < 0 or py_ < 0:
                continue
            kp = (px_, py_) if px_ < py_ else (py_, px_)
            if kp in aceitos and tam_d[px_] <= tam_d[x] * 1.02 and tam_d[py_] <= tam_d[y] * 1.02:
                embrulhos.add(kp)
        for k in embrulhos:
            del aceitos[k]

        # Pasta-mãe "parecida" só por causa de UMA filha idêntica (ex.: "Backup" x "2025", onde a
        # semelhança é toda do "Casamento Gui"): mostra a filha, que é a informação útil.
        def semelhanca(v):
            return min(v[1], v[2])
        derrubar = set()
        for k, v in aceitos.items():
            x, y = k
            px_, py_ = pai[x], pai[y]
            if px_ < 0 or py_ < 0:
                continue
            kp = (px_, py_) if px_ < py_ else (py_, px_)
            vp = aceitos.get(kp)
            if vp and semelhanca(vp) < 0.75 and v[0] >= 0.8 * vp[0] and semelhanca(v) >= semelhanca(vp) + 0.1:
                derrubar.add(kp)
        for k in derrubar:
            del aceitos[k]

        # Mostra só o nível mais alto: se as pastas-mãe também são parecidas, fica a mãe.
        finais = {}
        for (x, y), v in aceitos.items():
            px_, py_ = pai[x], pai[y]
            if px_ >= 0 and py_ >= 0:
                kp = (px_, py_) if px_ < py_ else (py_, px_)
                if kp in aceitos:
                    continue
            finais[(x, y)] = v

        # Cópias idênticas viram um grupo só (3 cópias = 1 cartão com 3 lugares).
        raiz_uf = {}

        def achar(p):
            while raiz_uf.get(p, p) != p:
                raiz_uf[p] = raiz_uf.get(raiz_uf[p], raiz_uf[p])
                p = raiz_uf[p]
            return p

        parecidas = []
        for (x, y), (s, px, py) in finais.items():
            if px >= 0.99 and py >= 0.99:
                rx, ry = achar(x), achar(y)
                if rx != ry:
                    raiz_uf[rx] = ry
            else:
                parecidas.append((x, y, s, px, py))
        clusters = {}
        for p in list(raiz_uf.keys()):
            clusters.setdefault(achar(p), set()).add(p)
        for (x, y), (s, px, py) in finais.items():
            if px >= 0.99 and py >= 0.99:
                clusters.setdefault(achar(x), set()).update((x, y))

        grupo_de = {}
        for rep, membros in clusters.items():
            for p in membros:
                grupo_de[p] = rep

        resultado = []
        for membros in clusters.values():
            membros = sorted(membros, key=lambda p: (a.d_mtime[p], p))
            tams = [tam_d[p] for p in membros]
            resultado.append({
                "tipo": "identicas",
                "comum": min(tams),
                "desperdicio": sum(tams) - max(tams),
                "pastas": [self._info_pasta(p, 1.0) for p in membros],
            })
        vistos = set()
        for x, y, s, px, py in sorted(parecidas, key=lambda t: -t[2]):
            # Se uma das pastas tem cópias idênticas, mostra o par uma vez só.
            chave = tuple(sorted((grupo_de.get(x, x), grupo_de.get(y, y))))
            if chave in vistos:
                continue
            vistos.add(chave)
            resultado.append({
                "tipo": "parecidas",
                "comum": s,
                "desperdicio": s,
                "pastas": [self._info_pasta(x, px), self._info_pasta(y, py)],
            })
        resultado.sort(key=lambda r: -r["desperdicio"])
        return resultado

    def _nome_disco(self, pasta):
        return None if self.disco is None else self.a.d_nome[self.disco[pasta]]

    def _info_pasta(self, p, pct):
        a = self.a
        mae = a.d_pai[p]
        rotulo = a.d_nome[p] if mae <= 0 else "%s › %s" % (a.d_nome[mae], a.d_nome[p])
        return {"id": p, "disco": self._nome_disco(p), "nome": a.d_nome[p], "rotulo": rotulo, "caminho": a.caminho_pasta(p), "tamanho": a.d_tamanho[p],
                "arquivos": a.d_arquivos[p], "modificado": a.d_mtime[p] or None, "pct": round(pct, 4)}

    # ------------------------------------------------------------ resultado

    def _montar(self, grupos, pastas):
        a = self.a
        cobertas = set()
        for r in pastas:
            for p in r["pastas"]:
                cobertas.add(p["id"])
        memo = {}

        def coberta(pasta):
            caminho = []
            p = pasta
            res = False
            while p >= 0:
                if p in memo:
                    res = memo[p]
                    break
                if p in cobertas:
                    res = True
                    break
                caminho.append(p)
                p = a.d_pai[p]
            for q in caminho:
                memo[q] = res
            return res

        total_desperdicio = 0
        desperdicio_fora = 0
        itens = []
        for tam, membros in grupos:
            desp = tam * (len(membros) - 1)
            total_desperdicio += desp
            dentro = all(coberta(a.f_pasta[f]) for f in membros)
            if not dentro:
                desperdicio_fora += desp
            itens.append((desp, tam, membros, dentro))
        itens.sort(key=lambda x: -x[0])

        arquivos = []
        cache_pastas = {}
        for desp, tam, membros, dentro in itens[:LIMITE_GRUPOS]:
            copias = []
            for f in sorted(membros, key=lambda f: a.f_mtime[f]):
                p = a.f_pasta[f]
                if p not in cache_pastas:
                    cache_pastas[p] = a.caminho_pasta(p)
                copias.append({"id": f, "disco": self._nome_disco(p), "nome": a.f_nome[f], "pasta_id": p, "pasta": cache_pastas[p],
                               "modificado": a.f_mtime[f] or None})
            arquivos.append({"tamanho": tam, "copias": copias, "desperdicio": desp,
                             "cat": util.categoria(a.f_nome[membros[0]]), "em_pasta_repetida": dentro})

        return {
            "modo": self.modo,
            "minimo": self.minimo,
            "so_entre_discos": self.so_entre_discos,
            "total_desperdicio": total_desperdicio,
            "desperdicio_fora_das_pastas": desperdicio_fora,
            "total_grupos": len(grupos),
            "total_copias": sum(len(m) - 1 for _, m in grupos),
            "pastas": pastas[:LIMITE_PASTAS],
            "total_pastas": len(pastas),
            "desperdicio_pastas": sum(r["desperdicio"] for r in pastas),
            "arquivos": arquivos,
            "sem_leitura": self.sem_leitura,
            "duracao": (time.time() - self.inicio),
        }
