# Criador de Grade de Fotos v7.0.0 — versão final

## Destaques

- Renderização Direct2D opcional na pré-visualização, mantendo o Canvas do Tkinter como alternativa compatível.
- Presets verticais e horizontais e composições combinadas.
- Melhorias na responsividade e no redesenho da interface.
- Exportação em lote para JPEG e PDF.
- Integração Google Drive por OAuth individual com escopo `drive.file`.
- Upload multipart otimizado, com acompanhamento da porcentagem enviada.
- Alerta final com o tempo de criação do ZIP e o tempo de upload ao Google Drive.
- Melhorias de estabilidade e organização do aplicativo.

## Google Drive

A autorização é feita no navegador. O token fica armazenado localmente no computador. O OAuth permanece em modo de teste; portanto, somente as contas cadastradas como usuários de teste no Google Cloud podem autorizar o aplicativo.

## Arquivos

- `Criador.de.Grade.de.Fotos.V7.Final.exe` — executável para Windows.
- `Cria a Grade de Fotos V7 Final.py` — código-fonte Python disponível no repositório.
- `Criador de Grade de Fotos V7 Final.spec` — configuração de compilação.
- `requirements-v7.txt` — dependências Python.

O executável foi compilado e passou por um teste inicial de abertura no Windows. O código-fonte passou pela verificação de sintaxe Python.