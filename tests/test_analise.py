import os
import random
import shutil
import tempfile
import threading
import unittest

os.environ.setdefault("RAIOX_DADOS", tempfile.mkdtemp(prefix="raiox-teste-"))

from raiox import dados  # noqa: E402
from raiox.analise import Analise  # noqa: E402
from raiox.duplicados import BuscaDuplicados  # noqa: E402


def escrever(caminho, tamanho, semente):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    rnd = random.Random(semente)
    with open(caminho, "wb") as f:
        f.write(bytes(rnd.getrandbits(8) for _ in range(tamanho)))


def foto(tamanho_base, i):
    return tamanho_base + i * 17


def retrato(arvore):
    """Tudo que existe na pasta: caminho -> (tamanho, mtime, conteúdo)."""
    r = {}
    for raiz, pastas, arquivos in os.walk(arvore):
        for a in arquivos:
            p = os.path.join(raiz, a)
            st = os.stat(p)
            with open(p, "rb") as f:
                r[p] = (st.st_size, st.st_mtime_ns, f.read())
        for d in pastas:
            r[os.path.join(raiz, d)] = "pasta"
    return r


class TestAnalise(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="raiox-arvore-")
        base = cls.dir
        # Um trabalho original com subpastas
        for i in range(30):
            escrever(os.path.join(base, "2024", "Casamento Ana", "RAW", "IMG_%04d.CR3" % i), foto(40_000, i), i)
            escrever(os.path.join(base, "2024", "Casamento Ana", "JPG", "IMG_%04d.jpg" % i), foto(9_000, i), 1000 + i)
        # Cópia inteira em outro lugar, com outro nome de pasta
        shutil.copytree(os.path.join(base, "2024", "Casamento Ana"),
                        os.path.join(base, "Backup antigo", "Casamento Ana - cópia"))
        # Terceira cópia
        shutil.copytree(os.path.join(base, "2024", "Casamento Ana"),
                        os.path.join(base, "HD velho", "Ana e Pedro"))
        # Cópia parcial: só os RAW + algumas exportações a mais
        shutil.copytree(os.path.join(base, "2024", "Casamento Ana", "RAW"),
                        os.path.join(base, "Entregas", "Ana parcial", "RAW"))
        for i in range(5):
            escrever(os.path.join(base, "Entregas", "Ana parcial", "extra_%d.jpg" % i), 50_000 + i, 5000 + i)
        # Arquivo renomeado (só o modo conteúdo acha)
        os.makedirs(os.path.join(base, "Soltos"))
        shutil.copy2(os.path.join(base, "2024", "Casamento Ana", "RAW", "IMG_0003.CR3"),
                     os.path.join(base, "Soltos", "foto_renomeada.cr3"))
        # Arquivo com mesmo nome e tamanho, conteúdo diferente (o rápido junta, o conteúdo separa)
        escrever(os.path.join(base, "Soltos", "video.mp4"), 120_000, 7)
        escrever(os.path.join(base, "Outros", "video.mp4"), 120_000, 8)
        escrever(os.path.join(base, "vazio.txt"), 0, 0)
        cls.antes = retrato(base)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def analisar(self):
        a = Analise(self.dir)
        a.executar(threading.Event())
        self.assertEqual(a.estado, "pronta")
        return a

    def test_tamanhos_batem_com_o_disco(self):
        a = self.analisar()
        total = sum(v[0] for v in self.antes.values() if v != "pasta")
        arquivos = sum(1 for v in self.antes.values() if v != "pasta")
        self.assertEqual(a.d_tamanho[0], total)
        self.assertEqual(a.d_arquivos[0], arquivos)
        self.assertEqual(len(a.f_nome), arquivos)
        # cada pasta: soma igual ao que está lá dentro, e faixa contínua de arquivos
        for i in range(len(a.d_nome)):
            caminho = a.caminho_pasta(i)
            esperado = sum(v[0] for p, v in self.antes.items()
                           if v != "pasta" and p.startswith(caminho + os.sep))
            self.assertEqual(a.d_tamanho[i], esperado, caminho)
            for f in a.faixa(i):
                self.assertTrue(a.caminho_arquivo(f).startswith(caminho + os.sep))

    def test_consultas(self):
        a = self.analisar()
        raiz = a.pasta(0)
        self.assertEqual(raiz["itens"][0]["tamanho"], max(x["tamanho"] for x in raiz["itens"]))
        maiores = a.maiores(0, limite=5)
        self.assertEqual(len(maiores), 5)
        self.assertTrue(all(maiores[k]["tamanho"] >= maiores[k + 1]["tamanho"] for k in range(4)))
        raws = a.maiores(0, cat="raw", limite=1000)
        self.assertTrue(raws and all(x["cat"] == "raw" for x in raws))
        tipos = a.tipos(0)
        self.assertEqual(sum(c["tamanho"] for c in tipos["categorias"]), a.d_tamanho[0])
        busca = a.buscar("renomeada")
        self.assertEqual(busca["total_arquivos"], 1)
        self.assertEqual(a.buscar("")["itens"], [])

    def test_salvar_e_abrir(self):
        a = self.analisar()
        dados.salvar_analise(a)
        b = Analise.de_salvo(dados.carregar_analise(a.raiz))
        self.assertEqual(list(b.f_tamanho), list(a.f_tamanho))
        self.assertEqual(b.pasta(0)["tamanho"], a.pasta(0)["tamanho"])
        self.assertTrue(any(x["raiz"] == a.raiz for x in dados.listar_analises()))

    def test_cancelar(self):
        ev = threading.Event()
        ev.set()
        a = Analise(self.dir)
        a.executar(ev)
        self.assertEqual(a.estado, "cancelada")

    def buscar(self, modo, minimo=1):
        a = self.analisar()
        d = BuscaDuplicados(a, modo, minimo, min_pasta=100_000)
        d.executar(threading.Event())
        self.assertEqual(d.estado, "pronta", d.erro)
        return a, d.resultado

    def test_duplicados_rapido(self):
        a, r = self.buscar("rapido")
        identicas = [g for g in r["pastas"] if g["tipo"] == "identicas"]
        self.assertEqual(len(identicas), 1, r["pastas"])
        nomes = sorted(p["nome"] for p in identicas[0]["pastas"])
        self.assertEqual(nomes, ["Ana e Pedro", "Casamento Ana", "Casamento Ana - cópia"])
        tam_trabalho = a.d_tamanho[a.d_nome.index("Casamento Ana")]
        self.assertEqual(identicas[0]["desperdicio"], 2 * tam_trabalho)
        # vídeo de mesmo nome e tamanho entra no modo rápido
        nomes_arq = {g["copias"][0]["nome"] for g in r["arquivos"]}
        self.assertIn("video.mp4", nomes_arq)
        self.assertNotIn("foto_renomeada.cr3", nomes_arq)

    def test_duplicados_conteudo(self):
        a, r = self.buscar("conteudo")
        nomes_arq = {c["nome"] for g in r["arquivos"] for c in g["copias"]}
        self.assertIn("foto_renomeada.cr3", nomes_arq)   # achou a cópia renomeada
        self.assertNotIn("video.mp4", nomes_arq)         # conteúdo diferente: não é cópia
        # a pasta parcial aparece como "quase iguais"
        parecidas = [g for g in r["pastas"] if g["tipo"] == "parecidas"]
        self.assertTrue(any("Ana parcial" in (p["nome"] for p in g["pastas"]) or
                            any("Ana parcial" in p["caminho"] for p in g["pastas"]) for g in parecidas),
                        r["pastas"])
        # segunda vez usa a memória (não lê de novo)
        d = BuscaDuplicados(a, "conteudo", 1)
        d.executar(threading.Event())
        self.assertEqual(d.bytes_lidos, 0)

    def test_minimo_de_tamanho(self):
        _, r = self.buscar("rapido", minimo=10 ** 9)
        self.assertEqual(r["total_grupos"], 0)

    def test_nada_foi_alterado(self):
        self.buscar("conteudo")
        self.buscar("rapido")
        self.assertEqual(retrato(self.dir), self.antes)


if __name__ == "__main__":
    unittest.main()
