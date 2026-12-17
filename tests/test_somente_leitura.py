"""Garante, lendo o próprio código, que o Raio-X não tem como apagar, mover ou alterar arquivos.

Só o raiox/dados.py pode gravar, e só dentro da pasta do app (ele confere isso em cada gravação).
"""

import ast
import os
import unittest

RAIZ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "raiox")

PROIBIDOS = {
    "remove", "unlink", "rmdir", "removedirs", "rmtree", "rename", "renames", "replace", "move",
    "copy", "copy2", "copyfile", "copytree", "truncate", "chmod", "chown", "utime", "makedirs", "mkdir",
    "write_text", "write_bytes", "symlink", "link", "send2trash", "startfile", "system",
}
SO_LEITURA = {"r", "rb", "rt"}


def chamadas(arvore):
    for no in ast.walk(arvore):
        if isinstance(no, ast.Call):
            f = no.func
            nome = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else None)
            yield nome, no


class TestSomenteLeitura(unittest.TestCase):
    def arquivos(self):
        for nome in sorted(os.listdir(RAIZ)):
            if nome.endswith(".py"):
                with open(os.path.join(RAIZ, nome), encoding="utf-8") as f:
                    yield nome, ast.parse(f.read())

    def test_nenhum_modulo_apaga_ou_move(self):
        for nome, arvore in self.arquivos():
            if nome == "dados.py":
                continue
            for chamada, no in chamadas(arvore):
                self.assertNotIn(chamada, PROIBIDOS, "%s:%d chama %s()" % (nome, no.lineno, chamada))

    def test_open_so_para_leitura(self):
        for nome, arvore in self.arquivos():
            if nome == "dados.py":
                continue
            for chamada, no in chamadas(arvore):
                if chamada != "open":
                    continue
                modo = "r"
                if len(no.args) > 1:
                    modo = ast.literal_eval(no.args[1])
                for kw in no.keywords:
                    if kw.arg == "mode":
                        modo = ast.literal_eval(kw.value)
                self.assertIn(modo, SO_LEITURA, "%s:%d abre arquivo com modo %r" % (nome, no.lineno, modo))

    def test_dados_so_grava_na_pasta_do_app(self):
        arvore = dict(self.arquivos())["dados.py"]
        for func in [n for n in ast.walk(arvore) if isinstance(n, ast.FunctionDef)]:
            nomes = {c for c, _ in chamadas(func)}
            grava = nomes & {"replace", "write", "connect", "makedirs"} or any(
                c == "open" and any(isinstance(a, ast.Constant) and a.value in ("wb", "a", "w") for a in n.args)
                for c, n in chamadas(func))
            if grava and func.name not in ("_dentro_da_pasta_do_app", "pasta_do_app"):
                self.assertTrue(nomes & {"_dentro_da_pasta_do_app", "_gravar"},
                                "dados.%s grava sem conferir a pasta" % func.name)

    def test_dados_recusa_fora_da_pasta(self):
        import tempfile
        os.environ["RAIOX_DADOS"] = tempfile.mkdtemp(prefix="raiox-teste-")
        from raiox import dados
        with self.assertRaises(PermissionError):
            dados._gravar(os.path.join(tempfile.gettempdir(), "fora.txt"), b"x")
        with self.assertRaises(PermissionError):
            dados._gravar(os.path.join(dados.pasta_do_app(), "..", "fora.txt"), b"x")

    def test_servidor_sem_rota_de_apagar(self):
        with open(os.path.join(RAIZ, "servidor.py"), encoding="utf-8") as f:
            texto = f.read().lower()
        for palavra in ("/api/apagar", "/api/excluir", "/api/deletar", "/api/mover", "/api/renomear", "/api/limpar"):
            self.assertNotIn(palavra, texto)


if __name__ == "__main__":
    unittest.main()
