import http.client
import json
import os
import shutil
import tempfile
import threading
import time
import unittest

os.environ.setdefault("RAIOX_DADOS", tempfile.mkdtemp(prefix="raiox-teste-"))

from raiox.servidor import Estado, criar_servidor  # noqa: E402


class TestServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="raiox-srv-")
        for i in range(3):
            os.makedirs(os.path.join(cls.dir, "p%d" % i))
            with open(os.path.join(cls.dir, "p%d" % i, "a.bin"), "wb") as f:
                f.write(b"x" * 5000)
        cls.estado = Estado()
        cls.srv = criar_servidor(cls.estado, 0)
        cls.porta = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def pedir(self, metodo, rota, corpo=None, cabecalhos=None):
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=10)
        h = {"Content-Type": "application/json"}
        h.update(cabecalhos or {})
        c.request(metodo, rota, body=json.dumps(corpo) if corpo is not None else None, headers=h)
        r = c.getresponse()
        texto = r.read()
        c.close()
        try:
            return r.status, json.loads(texto)
        except ValueError:
            return r.status, texto

    def test_fluxo_completo(self):
        s, _ = self.pedir("POST", "/api/analisar", {"caminho": self.dir})
        self.assertEqual(s, 200)
        for _ in range(100):
            if self.pedir("GET", "/api/estado")[1]["analise"]["estado"] == "pronta":
                break
            time.sleep(0.05)
        s, p = self.pedir("GET", "/api/pasta?id=0")
        self.assertEqual(s, 200)
        self.assertEqual(p["tamanho"], 15000)
        self.assertEqual(len(p["itens"]), 3)
        s, _ = self.pedir("POST", "/api/duplicados", {"modo": "rapido", "minimo": 1})
        self.assertEqual(s, 200)
        for _ in range(100):
            d = self.pedir("GET", "/api/duplicados")[1]
            if d["progresso"]["estado"] == "pronta":
                break
            time.sleep(0.05)
        self.assertEqual(d["resultado"]["total_grupos"], 1)
        self.assertEqual(d["resultado"]["total_desperdicio"], 10000)
        self.assertEqual(self.pedir("GET", "/api/pasta?id=999")[0], 404)
        self.assertEqual(self.pedir("GET", "/api/buscar?q=a.bin")[1]["total_arquivos"], 3)
        s, html = self.pedir("GET", "/")
        self.assertEqual(s, 200)
        self.assertIn(b"Raio-X", html)

    def test_recusa_outro_site(self):
        s, _ = self.pedir("POST", "/api/analisar", {"caminho": self.dir}, {"Origin": "http://site-malicioso.com"})
        self.assertEqual(s, 403)
        s, _ = self.pedir("GET", "/api/estado", None, {"Host": "malicioso.com"})
        self.assertEqual(s, 403)
        s, _ = self.pedir("POST", "/api/analisar", {"caminho": self.dir}, {"Content-Type": "text/plain"})
        self.assertEqual(s, 415)

    def test_arquivos_estaticos_nao_saem_da_pasta(self):
        s, _ = self.pedir("GET", "/../servidor.py")
        self.assertEqual(s, 404)
        s, _ = self.pedir("GET", "/%2e%2e/servidor.py")
        self.assertEqual(s, 404)

    def test_pasta_inexistente(self):
        s, r = self.pedir("POST", "/api/analisar", {"caminho": os.path.join(self.dir, "nao-existe")})
        self.assertEqual(s, 400)
        self.assertIn("Não encontrei", r["erro"])


if __name__ == "__main__":
    unittest.main()
