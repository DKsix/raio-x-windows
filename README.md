# Raio-X 🔍

**Mostra o que está ocupando o HD do Windows, sem mexer em nada.**

O Raio-X percorre um disco ou uma pasta e mostra o tamanho de cada pasta e arquivo, os maiores
arquivos e os **trabalhos copiados duas ou três vezes sem querer**. É só visualização: ele não apaga,
não move, não renomeia e não limpa nada. Quando você achar algo, clique em **Mostrar no Explorer**
e decida você o que fazer.

Feito para o computador principal de um estúdio de fotografia, onde ficam todos os trabalhos e
onde nenhum programa deveria ter o poder de apagar arquivo.

![Navegar pelas pastas](docs/imagens/navegar.png)

---

## Instalar

1. Abra a página de **[Releases](https://github.com/DKsix/raio-x-windows/releases/latest)**.
2. Baixe o **`RaioX-Instalador-….exe`** e abra.
3. O Windows pode avisar *"O Windows protegeu o computador"* (o app não tem assinatura paga).
   Clique em **Mais informações** → **Executar assim mesmo**.
4. Avance o instalador. Não precisa de senha de administrador.

Prefere não instalar? Baixe o **`RaioX-portatil-….zip`**, extraia e abra o `RaioX.exe`.

Guia com detalhes e solução de problemas: **[docs/INSTALAR.md](docs/INSTALAR.md)**.

**Requisitos:** Windows 10 ou 11 (64 bits). A janela usa o Microsoft Edge, que já vem no Windows.

---

## O que ele mostra

| Tela | Pra que serve |
|---|---|
| **Início** | Os discos do computador com espaço usado e livre. Analisa um disco inteiro ou uma pasta |
| **Navegar** | Igual ao *Armazenamento → Navegador de arquivos* do Mac: cada pasta com o tamanho, do maior pro menor. Clica e entra. Tem também o **Mapa**, com blocos do tamanho de cada pasta |
| **Maiores arquivos** | Os 300 maiores, filtrando por tipo (vídeos, RAW, fotos, catálogos do Lightroom, ZIP/ISO…) |
| **Duplicados** | **Pastas repetidas** (o trabalho inteiro copiado em outro lugar, mesmo com outro nome) e **arquivos repetidos**, com quanto espaço as cópias ocupam |
| **Tipos de arquivo** | Quanto do disco é vídeo, RAW, JPG, projeto… e por extensão |
| **Busca** | Acha pasta ou arquivo pelo nome dentro da análise |

![Duplicados](docs/imagens/duplicados.png)

| Mapa da pasta | Maiores arquivos |
|---|---|
| ![Mapa](docs/imagens/mapa.png) | ![Maiores arquivos](docs/imagens/maiores.png) |

*Prints tirados automaticamente no Windows, com um HD de exemplo.*

### Comparar um disco com outro

No **Início**, marque dois ou mais discos e clique em **Analisar os marcados juntos**. Em
**Duplicados**, deixe marcado *Só o que está em mais de um disco*. Os discos precisam estar
ligados. Antes de apagar algo, lembre que a cópia no outro disco pode ser o único backup.

### Duplicados: dois modos

- **Rápido (nome + tamanho):** instantâneo e não abre nenhum arquivo. Acha trabalhos copiados.
- **Pelo conteúdo:** lê só um pedacinho de cada arquivo (início, meio e fim) dos que têm o mesmo
  tamanho. Acha também cópias renomeadas. Da segunda vez é muito mais rápido.

Nas pastas, o Raio-X junta as cópias num cartão só: *"Casamento Ana e Pedro · 3 lugares · 46,7 GB cada"*,
e mostra também as **quase iguais** (por exemplo, uma pasta com só os RAW de um trabalho).

---

## Segurança: por que ele não tem como apagar nada

- **Não existe botão, menu ou função de apagar, mover, renomear ou limpar.** O único botão que mexe
  em algo fora do app é *Mostrar no Explorer*, que só abre uma janela do Explorer.
- Ele lê a **lista** de arquivos (nome, tamanho, data). No modo *Pelo conteúdo*, abre os arquivos
  **só para leitura**.
- Só grava na pasta dele mesmo, `%LOCALAPPDATA%\RaioX` (as análises salvas, para abrir de novo
  sem esperar). Todo o código que grava está em [`raiox/dados.py`](raiox/dados.py), e ele recusa
  qualquer caminho fora dessa pasta.
- Um teste automático ([`tests/test_somente_leitura.py`](tests/test_somente_leitura.py)) lê o código
  do app e falha se qualquer parte dele chamar funções de apagar, mover, renomear, copiar ou
  abrir arquivo para escrita. Esse teste roda toda vez que o app é compilado.
- O servidor interno só aceita conexões do próprio computador (`127.0.0.1`), recusa pedidos de
  outros sites e não usa internet.

---

## Perguntas

**Demora?** Um HD de 2 TB com algumas centenas de milhares de arquivos costuma levar poucos minutos
na primeira vez. Depois, *Abrir* uma análise anterior é instantâneo.

**O tamanho não bate com o do disco.** Na raiz do disco aparece uma linha *"Sistema, lixeira e pastas
sem acesso"*: é o espaço que o Windows não deixa um programa comum listar.

**Pastas com atalho (junction) aparecem duas vezes?** Não. Atalhos de pasta não são seguidos, para
nada ser contado em dobro.

**Funciona com HD externo e pendrive?** Sim, aparecem na tela inicial.

---

## Para quem quer mexer no código

Python 3.12, sem nenhuma biblioteca de fora (só a padrão). A tela é HTML/CSS/JS em `raiox/web/`.

```bash
python -m raiox --sem-janela      # sobe o app e mostra o endereço, para abrir no navegador
python -m unittest discover -s tests
```

A compilação para Windows (`RaioX.exe`, instalador e zip) é feita pelo GitHub Actions em
[`.github/workflows/compilar.yml`](.github/workflows/compilar.yml): roda os testes, compila com
PyInstaller, roda um autoteste no `.exe`, monta o instalador com Inno Setup e tira os prints.
Para lançar uma versão: `git tag v1.0.1 && git push --tags`.

Licença MIT.
