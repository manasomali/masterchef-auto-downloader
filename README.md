# MasterChef Auto Downloader

Programa para Windows que baixa sozinho os episódios do **MasterChef** publicados em partes
no canal [@MasterChefBrasilOficial](https://www.youtube.com/@MasterChefBrasilOficial), usando o
[yt-dlp](https://github.com/yt-dlp/yt-dlp). Ele também junta as partes num único vídeo e, se você
quiser, acelera o episódio para 1.25x.

O episódio que passa na terça na Band (MasterChef Profissionais) sai no YouTube na quarta, por volta
das 05:00, dividido em 5 partes:

```
EP. 09: 1/5 - DUELOS COM CAFÉ E REPRODUÇÃO MICHELIN | EP. 09 | TEMP. 06 | MASTERCHEF PROFISSIONAIS
```

Com o programa aberto, os episódios novos são baixados assim que aparecem no canal.

![Tela de episódios](docs/screenshots/episodios.png)

### Veja em 36 segundos

<img src="docs/video-tiktok.webp" alt="Vídeo mostrando o programa: acha os episódios, baixa as 5 partes, junta, acelera e avisa quando está pronto" width="300">

## Funcionalidades

- **Download automático**: verifica o canal de tempos em tempos e baixa os episódios novos.
- **Download manual**: lista os episódios a partir de uma data e baixa os que você escolher.
- **Juntar partes**: as 5 partes viram um único `.mp4`, sem perder qualidade.
- **Acelerar o vídeo**: 1.1x, 1.25x, 1.5x, 1.75x ou 2x, com o áudio no tom normal. Usa a placa de
  vídeo (NVIDIA, Intel ou AMD) quando disponível.
- **Escolher a data**: por calendário, digitando ou pelos atalhos de 7, 30 e 90 dias.
- **Abrir os vídeos**: cada episódio baixado tem um botão que mostra o arquivo no Explorador.
- **Bandeja do sistema**: roda em segundo plano, inicia com o Windows e avisa quando um episódio
  fica pronto.
- Reconhece **MasterChef Profissionais** e **MasterChef Brasil**, e ignora cortes, "A LIVE" e
  outros vídeos do canal.
- Tema escuro e claro.

## Instalação

### Opção 1: instalador (recomendado)

1. Na página de [Releases](https://github.com/manasomali/masterchef-auto-downloader/releases/latest),
   baixe o arquivo **`MasterChef-Auto-Downloader-<versão>-instalador.exe`**.
2. Abra o arquivo. Como o instalador não é assinado digitalmente, o Windows pode mostrar
   "O Windows protegeu o computador": clique em **Mais informações → Executar assim mesmo**.
3. Avance até o fim, marcando **Criar um atalho na área de trabalho** se quiser.

Não precisa instalar mais nada: o Python, o ffmpeg, o Deno e o yt-dlp já vêm dentro do programa. Ele
é instalado só para o seu usuário, sem pedir senha de administrador, e aparece no menu Iniciar.

- **Atualizar:** quando sair uma versão nova, o programa avisa em Configurações → **Sobre**. Baixe
  o novo instalador e rode por cima; as configurações são mantidas. O yt-dlp se atualiza sozinho.
- **Desinstalar:** Configurações do Windows → Aplicativos → MasterChef Auto Downloader.
- **Sem instalar:** baixe o `...-portatil.zip`, extraia e abra o `MasterChef.exe`.

### Opção 2: pelo código-fonte

#### 1. Instale os pré-requisitos

Abra o **PowerShell** e rode os comandos abaixo (pule os que você já tiver instalado):

```powershell
winget install Python.Python.3.13
```

```powershell
winget install Gyan.FFmpeg
```

```powershell
winget install OpenJS.NodeJS.LTS
```

- **Python 3.10 ou mais novo** roda o programa.
- **ffmpeg** junta e acelera os vídeos.
- **Node.js** é exigido pelo yt-dlp para baixar do YouTube. O Deno também serve.

Depois de instalar, feche e abra o PowerShell de novo para que os comandos sejam encontrados.

#### 2. Baixe o projeto

Com o Git:

```powershell
git clone https://github.com/manasomali/masterchef-auto-downloader.git
```

Sem o Git: na página do repositório, clique em **Code → Download ZIP** e extraia o arquivo.

#### 3. Instale o programa

Dentro da pasta do projeto, dê dois cliques em **`instalar.bat`**. Ele cria um ambiente Python
só para o programa e instala o yt-dlp e as outras dependências. Ao final, ele avisa se faltar o
ffmpeg ou o Node.js e pergunta se você quer um **atalho na área de trabalho** (responda `S`).

#### 4. Abra o programa

Dê dois cliques no atalho **MasterChef Auto Downloader** na área de trabalho ou em
**`iniciar.bat`**.

Para criar o atalho depois (ou recriá-lo, se você mover a pasta do projeto), rode na pasta do
projeto:

```powershell
.venv\Scripts\python.exe masterchef.pyw --criar-atalho
```

Para fixar o programa no menu Iniciar ou na barra de tarefas, clique com o botão direito no atalho
e escolha **Fixar em Iniciar** ou **Fixar na barra de tarefas**.

## Como usar

### Passo 1: configure

Na tela **Configurações**, escolha a **pasta de destino**, a **qualidade** e quais **programas**
baixar. As mudanças são salvas automaticamente.

![Configurações](docs/screenshots/configuracoes.png)

Ainda em Configurações, em **Vídeo final**, escolha se quer **juntar as partes** num arquivo só e
se quer **acelerar** o episódio. A tela mostra qual codificador foi encontrado; com placa de vídeo,
acelerar um episódio inteiro leva poucos minutos.

![Vídeo final e automação](docs/screenshots/configuracoes-video.png)

### Passo 2: baixe os episódios que já saíram

1. Na tela **Episódios**, escolha a data inicial em **A partir de**: digite, use o calendário ou
   clique num atalho.
2. Clique em **Procurar**. Cada episódio aparece num cartão com o status e uma barrinha por parte
   (verde = baixada, cinza = já está no YouTube, apagada = ainda não saiu).
3. Clique em **Baixar pendentes** para baixar tudo o que falta. Para escolher, marque os cartões e
   clique em **Baixar selecionados**.

![Calendário](docs/screenshots/calendario.png)

### Passo 3: deixe no automático

Com **Download automático** ligado (canto inferior esquerdo), o programa verifica o canal e baixa
os episódios novos sozinho. Em Configurações → **Automação** você escolhe:

- **Verificar a cada**: de quanto em quanto tempo ele olha o canal (padrão 30 minutos).
- **Dias da verificação**: em quais dias da semana ele verifica. O padrão é **quarta** (dia em que
  o episódio de terça sai) e **quinta** (repescagem, caso o computador estivesse desligado ou as
  partes tenham atrasado). Nos outros dias o programa fica parado, sem acessar o YouTube. A
  próxima verificação aparece no canto inferior esquerdo.
- **Esperar todas as partes**: por padrão ele só começa quando as 5 partes estiverem no YouTube.

Os botões da tela Episódios funcionam em qualquer dia.

![Automação com os dias da semana](docs/screenshots/automacao.png)

Para não precisar lembrar de abrir o programa, ligue **Iniciar com o Windows** e
**Iniciar minimizado** em Configurações. Com o automático ligado, o botão **X** só esconde a
janela: o programa continua rodando na bandeja, perto do relógio. Para fechar de verdade, clique
com o botão direito no ícone e escolha **Sair**.

### Passo 4: assista

Quando um episódio fica pronto, o Windows mostra um aviso e a barra de baixo ganha o botão
**Mostrar arquivo**. Cada episódio baixado também tem o botão **Abrir**, e o botão de pasta no
topo da tela abre a pasta dos vídeos.

![Tema claro com episódio pronto](docs/screenshots/episodios-claro.png)

Os vídeos ficam organizados assim:

```
D:\Videos\MasterChef\
└── MasterChef Profissionais - Temporada 06\
    ├── MasterChef Profissionais T06E09 - Duelos com Café e Reprodução Michelin [1.25x].mp4
    └── partes\
        ├── MasterChef Profissionais T06E09 - ... - Parte 1 de 5.mp4
        └── ...
```

## Referência

### Todas as opções

| Opção | O que faz |
|---|---|
| Pasta de destino | Onde salvar. É criada uma subpasta por programa e temporada. |
| Qualidade | Melhor disponível, 1080p, 720p ou 480p. |
| Programas | MasterChef Profissionais, MasterChef Brasil e outros. |
| Juntar partes em um único arquivo | Junta as partes sem recodificar. As partes ficam em `partes\`. |
| Apagar as partes depois de juntar | Mantém só o arquivo completo. |
| Acelerar o vídeo final | Acelera para a velocidade escolhida. O arquivo ganha o sufixo `[1.25x]`. |
| Download automático / Verificar a cada | Verifica o canal a cada 15 min, 30 min, 1 h, 2 h ou 6 h. |
| Dias da verificação | Dias da semana em que a verificação automática roda (padrão: quarta e quinta). |
| Esperar todas as partes | Só começa quando todas as partes estiverem no YouTube. |
| Iniciar com o Windows / minimizado | Abre junto com o Windows, escondido na bandeja. |
| Aparência | Escuro, Claro ou igual ao Windows (Sistema). |

### Sem interface (Agendador de Tarefas)

Para usar o Agendador de Tarefas do Windows no lugar do download automático, agende o programa
com a opção `--uma-vez`. Pelo instalador:

```powershell
& "$env:LOCALAPPDATA\Programs\MasterChef Auto Downloader\MasterChef.exe" --uma-vez
```

Pelo código-fonte:

```powershell
.venv\Scripts\python.exe masterchef.pyw --uma-vez
```

Esse comando verifica o canal, baixa o que faltar e sai, usando as configurações salvas pela
interface. A opção `--minimizado` abre o programa direto na bandeja.

### Onde ficam os dados

Pelo instalador, tudo fica em `%LOCALAPPDATA%\MasterChef Auto Downloader`, que é mantida ao
atualizar ou desinstalar. Pelo código-fonte, fica na pasta `dados\` do projeto, que não vai para
o Git:

| Arquivo | Conteúdo |
|---|---|
| `config.json` | Configurações. |
| `estado.json` | O que já foi baixado e o cache das datas. Apague uma entrada para baixar de novo. |
| `masterchef.log` | Histórico, também visível na tela **Atividade**. |
| `miniaturas\` | Cache das miniaturas dos vídeos. |
| `yt-dlp\` | Versão mais nova do yt-dlp, baixada pelo programa (só no instalador). |

### Problemas comuns

- **Os downloads pararam de funcionar.** O YouTube muda com frequência. Pelo instalador, vá em
  Configurações → Sobre → **Verificar** e depois **Reiniciar**. Pelo código-fonte, rode
  `atualizar-yt-dlp.bat`.
- **Aparece "ffmpeg não encontrado"** (código-fonte). Instale o ffmpeg
  (`winget install Gyan.FFmpeg`) e abra o programa de novo.
- **Aviso sobre "JavaScript runtime"** (código-fonte). Instale o Node.js
  (`winget install OpenJS.NodeJS.LTS`).
- **Acelerar está lento.** Sem placa de vídeo compatível, o vídeo é recodificado pelo processador,
  o que pode levar vários minutos por episódio.
- **Aparece "O programa já está aberto".** Só uma cópia roda por vez. Procure o ícone na bandeja,
  perto do relógio.

## Como funciona

1. Lista os vídeos mais recentes do canal com o yt-dlp, pedindo os títulos em português (sem isso,
   o YouTube pode devolver a tradução automática em inglês).
2. Reconhece as partes pelo título (`EP. 09: 1/5 - ...` ou `EP. 16 - 1/5: ...`) e agrupa por
   programa, temporada e episódio.
3. Busca a data de publicação de cada episódio e guarda em cache. O canal publica muitos cortes por
   dia, então a busca vai mais fundo até chegar na data escolhida.
4. Baixa as partes em H.264 + AAC, para que possam ser juntadas pelo ffmpeg sem recodificar.
5. Se a opção estiver ligada, acelera o vídeo com `setpts`/`atempo`, mantendo o fps original.

## Publicar uma nova versão

Para quem mantém o projeto:

1. Atualize `__version__` em `masterchef/__init__.py` (por exemplo, `1.1.0`) e faça o commit.
2. Crie e envie a tag com o mesmo número:

   ```powershell
   git tag v1.1.0
   ```

   ```powershell
   git push origin v1.1.0
   ```

3. O workflow **Release** do GitHub Actions gera o instalador e a versão portátil e publica o
   release. Quem já usa o programa vê o aviso em Configurações → Sobre.

Para gerar os arquivos no próprio computador (o instalador precisa do
[Inno Setup 6](https://jrsoftware.org/isinfo.php); sem ele, sai só a versão portátil):

```powershell
powershell -ExecutionPolicy Bypass -File instalador\build.ps1
```

## Aviso

Projeto pessoal, sem relação com a Band, o MasterChef ou o YouTube. Os vídeos pertencem aos seus
detentores. Use o programa só para assistir aos episódios e respeite os termos de uso do YouTube.
