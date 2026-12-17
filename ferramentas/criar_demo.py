"""Cria um "HD de fotógrafo" de mentira para testar e tirar prints do Raio-X.

Os arquivos são esparsos: mostram o tamanho de verdade mas quase não ocupam disco (APFS, ext4
e NTFS). Se o disco começar a encher de verdade, o script para sozinho.
Com --pequeno os tamanhos são divididos por 1000.

Uso: python ferramentas/criar_demo.py PASTA_DESTINO [--pequeno]
"""

import os
import random
import shutil
import sys

MB = 1024 * 1024


def esparso(f):
    """No Windows (NTFS) o arquivo só fica esparso se for marcado antes de crescer."""
    if os.name != "nt":
        return
    import ctypes
    import msvcrt
    from ctypes import wintypes
    devolvidos = wintypes.DWORD()
    ok = ctypes.windll.kernel32.DeviceIoControl(
        wintypes.HANDLE(msvcrt.get_osfhandle(f.fileno())), 0x900C4,  # FSCTL_SET_SPARSE
        None, 0, None, 0, ctypes.byref(devolvidos), None)
    if not ok:
        raise SystemExit("Não consegui criar arquivo esparso; use --pequeno")


def estender(f, tamanho):
    """Aumenta o arquivo sem gravar zeros (no Windows, f.truncate grava zeros de verdade)."""
    if os.name != "nt":
        f.truncate(tamanho)
        return
    import ctypes
    import msvcrt
    from ctypes import wintypes
    f.flush()
    k32 = ctypes.windll.kernel32
    h = wintypes.HANDLE(msvcrt.get_osfhandle(f.fileno()))
    if not k32.SetFilePointerEx(h, ctypes.c_longlong(tamanho), None, 0) or not k32.SetEndOfFile(h):
        raise SystemExit("Não consegui aumentar o arquivo esparso")
    f.seek(0, 2)


def criar(caminho, tamanho, escala):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "wb") as f:
        esparso(f)
        tamanho = max(1, int(tamanho / escala))
        # um byte diferente no início para o modo "conteúdo" não achar tudo igual
        f.write(os.urandom(min(64, tamanho)))
        estender(f, tamanho)


def copiar_esparso(origem, destino, escala=1):
    """Imita uma cópia sem copiar bytes: recria cada arquivo vazio com o mesmo tamanho e início.

    (shutil.copytree expande arquivos esparsos em dados de verdade e pode lotar o disco.)
    """
    for raiz, _, arquivos in os.walk(origem):
        for a in arquivos:
            src = os.path.join(raiz, a)
            dst = os.path.join(destino, os.path.relpath(src, origem))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(src, "rb") as f:
                inicio = f.read(64)
            with open(dst, "wb") as f:
                esparso(f)
                f.write(inicio)
                estender(f, os.path.getsize(src))
    vigiar(destino)


LIVRE_NO_INICIO = {}


def vigiar(pasta, limite=300 * MB):
    """Para tudo se os arquivos começarem a ocupar disco de verdade."""
    if os.name == "nt":  # sem st_blocks no Windows: confere o espaço livre do disco
        raiz = os.path.splitdrive(os.path.abspath(pasta))[0] + "\\"
        livre = shutil.disk_usage(raiz).free
        inicio = LIVRE_NO_INICIO.setdefault(raiz, livre)
        if inicio - livre > max(limite, 3 * 1024 * MB):  # o disco oscila com o arquivo de paginação
            raise SystemExit("Abortado: a demo já ocupa %d MB de verdade" % ((inicio - livre) // MB))
        return
    usado = 0
    for raiz, _, arquivos in os.walk(pasta):
        for a in arquivos:
            st = os.stat(os.path.join(raiz, a))
            usado += getattr(st, "st_blocks", 0) * 512
    if usado > limite:
        raise SystemExit("Abortado: a demo já ocupa %d MB de verdade em %s" % (usado // MB, pasta))


def trabalho(base, nome, fotos, videos, rnd, escala):
    for i in range(fotos):
        criar(os.path.join(base, nome, "RAW", "IMG_%04d.CR3" % (i + 1)), rnd.randint(24, 34) * MB + rnd.randint(0, MB), escala)
    for i in range(fotos // 3):
        criar(os.path.join(base, nome, "Editadas", "%s_%03d.jpg" % (nome.split()[0], i + 1)), rnd.randint(6, 14) * MB + rnd.randint(0, MB), escala)
    for i in range(videos):
        criar(os.path.join(base, nome, "Vídeo", "C%04d.MP4" % (i + 1)), rnd.randint(900, 4200) * MB + rnd.randint(0, MB), escala)
    criar(os.path.join(base, nome, "Lightroom", nome + ".lrcat"), rnd.randint(150, 700) * MB, escala)


def main():
    destino = os.path.abspath(sys.argv[1])
    escala = 1000 if "--pequeno" in sys.argv else 1
    rnd = random.Random(42)
    hd = os.path.join(destino, "HD Fotos")
    if os.path.exists(hd):
        raise SystemExit("Já existe: %s (apague antes)" % hd)
    os.makedirs(hd)
    vigiar(hd)
    trabalhos = {
        "2024": [("Casamento Ana e Pedro", 420, 14), ("15 anos Maria Clara", 260, 6), ("Ensaio gestante Júlia", 120, 2),
                 ("Formatura Medicina", 380, 9), ("Batizado Davi", 90, 2)],
        "2025": [("Casamento Léo e Carol", 510, 18), ("Pré-wedding Lucas e Bia", 180, 8), ("Ensaio família Souza", 110, 1),
                 ("Aniversário 1 ano Helena", 140, 3)],
        "2026": [("Casamento Rafa e Lu", 460, 16), ("Crisma Paróquia", 210, 2), ("Natal 2026 - minis", 300, 0)],
    }
    for ano, lista in trabalhos.items():
        for nome, fotos, videos in lista:
            trabalho(os.path.join(hd, "Trabalhos", ano), nome, fotos, videos, rnd, escala)
            vigiar(hd)

    # Trabalhos copiados sem querer
    copiar_esparso(os.path.join(hd, "Trabalhos", "2024", "Casamento Ana e Pedro"),
                    os.path.join(hd, "Backup HD antigo", "Casamento Ana e Pedro"))
    copiar_esparso(os.path.join(hd, "Trabalhos", "2024", "Casamento Ana e Pedro"),
                    os.path.join(hd, "Área de trabalho antiga", "Ana e Pedro (cópia)"))
    copiar_esparso(os.path.join(hd, "Trabalhos", "2025", "Casamento Léo e Carol"),
                    os.path.join(hd, "Backup HD antigo", "Léo e Carol"))
    # Cópia parcial: só os RAW, mais umas exportações
    copiar_esparso(os.path.join(hd, "Trabalhos", "2024", "Formatura Medicina", "RAW"),
                    os.path.join(hd, "Pendrive cliente", "Formatura Medicina", "RAW"))
    for i in range(20):
        criar(os.path.join(hd, "Pendrive cliente", "Formatura Medicina", "Prévia_%02d.jpg" % i), 8 * MB, escala)
    # Soltos
    for i in range(12):
        criar(os.path.join(hd, "Downloads", "Música para reels %02d.mp3" % i), rnd.randint(4, 12) * MB, escala)
    criar(os.path.join(hd, "Downloads", "DaVinci_Resolve_Studio_19.zip"), 4300 * MB, escala)
    criar(os.path.join(hd, "Downloads", "Windows 11.iso"), 6100 * MB, escala)
    criar(os.path.join(hd, "Orçamentos", "Tabela 2026.pdf"), 3 * MB, escala)
    vigiar(hd)
    print("Demo criada em", hd)


if __name__ == "__main__":
    main()
