"""Coisas do sistema: discos, caminhos, tipos de arquivo e o botão "Mostrar no Explorer".

Nada aqui grava, move ou apaga arquivo. Só lê e abre janelas do Explorer.
"""

import os
import shutil
import string
import subprocess
import sys

IS_WIN = os.name == "nt"

FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4


# ---------------------------------------------------------------- caminhos

def to_os(caminho):
    """Caminho que o Windows aceita mesmo passando de 260 letras (prefixo \\\\?\\)."""
    if not IS_WIN:
        return caminho
    if caminho.startswith("\\\\?\\"):
        return caminho
    p = os.path.abspath(caminho)
    if p.startswith("\\\\"):
        return "\\\\?\\UNC\\" + p[2:]
    return "\\\\?\\" + p


def normalizar_raiz(caminho):
    p = os.path.abspath(os.path.expanduser(caminho.strip().strip('"')))
    if IS_WIN and len(p) == 2 and p[1] == ":":
        p += "\\"
    return p


def eh_link(entrada):
    """Atalhos de pasta (symlink/junction) não são seguidos, para não contar nada duas vezes."""
    try:
        if entrada.is_symlink():
            return True
        juncao = getattr(entrada, "is_junction", None)
        return bool(juncao and juncao())
    except OSError:
        return True


def eh_oculta(entrada):
    if entrada.name.startswith("."):
        return True
    if not IS_WIN:
        return False
    try:
        attrs = entrada.stat(follow_symlinks=False).st_file_attributes
    except (OSError, AttributeError):
        return False
    return bool(attrs & (FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM))


# ---------------------------------------------------------------- tipos

CATEGORIAS = [
    ("video", "Vídeos", "#f0883e",
     "mp4 mov mxf avi mkv mts m2ts m2t wmv m4v 3gp braw r3d mpg mpeg webm insv lrv vob flv"),
    ("raw", "Fotos RAW", "#a371f7",
     "cr2 cr3 crw nef nrw arw srf sr2 raf dng orf rw2 pef srw x3f 3fr iiq erf mef mos kdc rwl"),
    ("foto", "Fotos", "#3fb950",
     "jpg jpeg png heic heif tif tiff webp bmp gif jfif avif"),
    ("projeto", "Projetos e edição", "#58a6ff",
     "psd psb lrcat lrcat-data lrdata lrprev lrtemplate xmp prproj drp drt aep aepx fcpxml ai indd "
     "idml afphoto afdesign cube xcf blend kra eps svg"),
    ("audio", "Áudio", "#db61a2", "mp3 wav aac m4a flac aif aiff ogg wma opus"),
    ("documento", "Documentos", "#d29922",
     "pdf doc docx xls xlsx ppt pptx txt csv odt ods odp rtf pages numbers key md"),
    ("compactado", "Compactados e backups", "#39c5cf",
     "zip rar 7z tar gz tgz bz2 xz iso dmg bak img vhd vhdx vmdk tib wim"),
    ("programa", "Programas", "#8b949e", "exe msi dll sys cab appx msix bat cmd"),
    ("outros", "Outros", "#6e7681", ""),
]

EXT_CAT = {}
for _id, _nome, _cor, _exts in CATEGORIAS:
    for _e in _exts.split():
        EXT_CAT[_e] = _id

INFO_CATEGORIAS = [{"id": c[0], "nome": c[1], "cor": c[2]} for c in CATEGORIAS]


def extensao(nome):
    i = nome.rfind(".")
    if i <= 0 or i == len(nome) - 1:
        return ""
    return nome[i + 1:].lower()


def categoria(nome):
    return EXT_CAT.get(extensao(nome), "outros")


# ---------------------------------------------------------------- discos

def _rotulo_windows(raiz):
    import ctypes
    buf = ctypes.create_unicode_buffer(261)
    ok = ctypes.windll.kernel32.GetVolumeInformationW(
        ctypes.c_wchar_p(raiz), buf, 261, None, None, None, None, 0)
    return buf.value if ok else ""


def discos():
    saida = []
    if IS_WIN:
        import ctypes
        k32 = ctypes.windll.kernel32
        mascara = k32.GetLogicalDrives()
        nomes_tipo = {2: ("removivel", "Disco removível"), 3: ("local", "Disco local"),
                      4: ("rede", "Unidade de rede"), 6: ("local", "Disco de memória")}
        for i, letra in enumerate(string.ascii_uppercase):
            if not (mascara >> i) & 1:
                continue
            raiz = letra + ":\\"
            tipo = k32.GetDriveTypeW(ctypes.c_wchar_p(raiz))
            if tipo not in nomes_tipo:
                continue  # leitor de CD, sem mídia etc.
            try:
                uso = shutil.disk_usage(raiz)
            except OSError:
                continue
            try:
                rotulo = _rotulo_windows(raiz)
            except Exception:
                rotulo = ""
            chave, padrao = nomes_tipo[tipo]
            saida.append({
                "caminho": raiz,
                "nome": "%s (%s:)" % (rotulo or padrao, letra),
                "tipo": chave,
                "total": uso.total, "livre": uso.free, "usado": uso.used,
            })
    else:
        # Fora do Windows (só para desenvolver): pasta pessoal e disco do sistema.
        for raiz, nome in ((os.path.expanduser("~"), "Pasta pessoal"), ("/", "Disco do sistema")):
            try:
                uso = shutil.disk_usage(raiz)
            except OSError:
                continue
            saida.append({"caminho": raiz, "nome": nome, "tipo": "local",
                          "total": uso.total, "livre": uso.free, "usado": uso.used})
    return saida


def uso_do_disco(caminho):
    try:
        u = shutil.disk_usage(to_os(caminho) if IS_WIN else caminho)
        return {"total": u.total, "livre": u.free, "usado": u.used}
    except OSError:
        return None


def eh_raiz_de_disco(caminho):
    if IS_WIN:
        return len(caminho) == 3 and caminho[1:] == ":\\"
    return caminho == "/"


# ---------------------------------------------------------------- seletor de pasta

def subpastas(caminho):
    """Lista as subpastas de um caminho (para o seletor de pasta). Sem caminho: os discos."""
    if not caminho:
        return {"caminho": "", "pai": None,
                "itens": [{"nome": d["nome"], "caminho": d["caminho"]} for d in discos()]}
    caminho = normalizar_raiz(caminho)
    itens = []
    with os.scandir(to_os(caminho)) as it:
        for e in it:
            try:
                if eh_link(e) or not e.is_dir(follow_symlinks=False) or eh_oculta(e):
                    continue
            except OSError:
                continue
            itens.append({"nome": e.name, "caminho": os.path.join(caminho, e.name)})
    itens.sort(key=lambda x: x["nome"].casefold())
    pai = os.path.dirname(caminho.rstrip("\\/")) if not eh_raiz_de_disco(caminho) else ""
    if pai == caminho:
        pai = ""
    if IS_WIN and pai and len(pai) == 2:
        pai += "\\"
    return {"caminho": caminho, "pai": pai, "itens": itens}


# ---------------------------------------------------------------- Explorer

def mostrar_no_explorer(caminho, eh_pasta):
    """Abre o Explorer na pasta, ou com o arquivo selecionado. Não abre nem executa o arquivo."""
    if IS_WIN:
        if eh_pasta:
            subprocess.Popen(["explorer", os.path.normpath(caminho)])
        else:
            # Nomes de arquivo no Windows não podem ter aspas, então isto é seguro.
            subprocess.Popen('explorer /select,"%s"' % os.path.normpath(caminho))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", caminho] if eh_pasta else ["open", "-R", caminho])
    else:
        subprocess.Popen(["xdg-open", caminho if eh_pasta else os.path.dirname(caminho)])
