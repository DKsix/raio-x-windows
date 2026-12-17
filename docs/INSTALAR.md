# Instalar o Raio-X no Windows

## Jeito 1: instalador (recomendado)

1. No computador onde vai usar, abra
   **https://github.com/DKsix/raio-x-windows/releases/latest**
2. Em **Assets**, clique em **`RaioX-Instalador-<versão>.exe`** para baixar.
3. Abra o arquivo baixado (normalmente em *Downloads*).
4. Se aparecer a tela azul **"O Windows protegeu o computador"**:
   - clique em **Mais informações**;
   - clique em **Executar assim mesmo**.

   Isso aparece porque o app não tem certificado de assinatura (custa caro por ano). O código está
   todo aberto aqui no GitHub.
5. Avance o instalador. Marque *"Criar atalho na Área de Trabalho"* se quiser.
6. No fim, deixe marcado **"Abrir o Raio-X agora"**.

Ele fica no Menu Iniciar como **Raio-X**. Instala só para o seu usuário, sem pedir senha de
administrador.

## Jeito 2: portátil (sem instalar)

1. Na mesma página, baixe **`RaioX-portatil-<versão>.zip`**.
2. Clique com o botão direito → **Extrair tudo…** e escolha uma pasta.
3. Dentro da pasta `RaioX`, abra **`RaioX.exe`**.

## Usar

1. Na tela inicial, clique em **Analisar este disco** no HD que quer ver (ou em
   *Analisar uma pasta específica…*).
2. Espere a contagem terminar.
3. Use o menu da esquerda: **Navegar**, **Maiores arquivos**, **Duplicados**, **Tipos de arquivo**.
4. Achou algo? Clique em **Mostrar** e o Explorer abre na pasta certa. Lá você decide o que fazer.

Fechar a janela fecha o app.

## Atualizar

Baixe e rode o instalador novo. Ele substitui a versão antiga e mantém as análises salvas.

## Desinstalar

*Configurações → Aplicativos → Raio-X → Desinstalar.* Sai o app e a pasta de dados dele
(`%LOCALAPPDATA%\RaioX`). Nenhum arquivo seu é tocado.

## Problemas

| O que acontece | O que fazer |
|---|---|
| O antivírus bloqueou | Programas feitos com PyInstaller às vezes levam um alarme falso. Use *Restaurar/Permitir* no antivírus, ou use a versão portátil |
| A janela abriu no navegador, com barra de endereço | O Edge não foi encontrado. Funciona igual. Para a janela própria, instale/atualize o Microsoft Edge |
| "Sem permissão de leitura" em algumas pastas | Pastas do sistema ou de outros usuários. O Raio-X mostra o espaço delas junto, na linha *Sistema, lixeira e pastas sem acesso* |
| Abri o app de novo e não apareceu nada | Ele já estava aberto. A janela nova aparece em alguns segundos |
| Algo deu errado | O registro de erros fica em `%LOCALAPPDATA%\RaioX\raiox.log` |
