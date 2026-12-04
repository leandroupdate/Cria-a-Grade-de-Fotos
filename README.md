# Criador de Grade de Fotos

Aplicativo para Windows que organiza fotografias e cria grades para impressão, com presets, pré-visualização e exportação em lote.

## Versão final — v7.0.0

A versão 7 reúne a interface com renderização Direct2D opcional, exportação de JPEG/PDF, integração OAuth com Google Drive e melhorias no envio de arquivos ZIP.

### Destaques

- Presets verticais e horizontais, incluindo combinações de composições.
- Pré-visualização com atualização do posicionamento e dos textos.
- Renderização Direct2D opcional, com fallback para o Canvas do Tkinter.
- Exportação em lote para JPEG e PDF.
- Envio de ZIP ao Google Drive usando OAuth e o escopo `drive.file`.
- Barra de progresso do upload, com acompanhamento dos bytes enviados.
- Exibição separada do tempo de criação do ZIP e do tempo de upload ao Google Drive.
- Restauração das últimas pastas utilizadas e melhorias de responsividade.

## Baixar o aplicativo

Acesse a [Release v7.0.0](https://github.com/leandroupdate/Cria-a-Grade-de-Fotos/releases/tag/v7.0.0) para baixar o executável para Windows.

## Código-fonte

- Aplicativo: `Cria a Grade de Fotos V7 Final.py`
- Configuração de compilação: `Criador de Grade de Fotos V7 Final.spec`
- Dependências: `requirements-v7.txt`

### Executar pelo código-fonte

Requer Windows e Python 3.12 ou superior. Instale as dependências:

```powershell
py -m pip install -r requirements-v7.txt
py ".\Cria a Grade de Fotos V7 Final.py"
```

O arquivo `credentials.json` não é distribuído no repositório por conter a configuração do cliente OAuth. Se não estiver incorporado no executável, o aplicativo permite selecionar o JSON do cliente OAuth localmente. O OAuth do projeto está em modo de teste; somente as contas cadastradas como usuários de teste no Google Cloud podem autorizar a conexão.

Para recompilar, coloque os arquivos de ícone e, se desejado, o `credentials.json` na mesma pasta do `.spec`, depois execute:

```powershell
py -m PyInstaller --noconfirm --clean ".\Criador de Grade de Fotos V7 Final.spec"
```

## Versões anteriores

As versões 4, 5 e 6 continuam disponíveis no histórico e nas [Releases](https://github.com/leandroupdate/Cria-a-Grade-de-Fotos/releases).

## Tecnologias

Python, Tkinter/ttkbootstrap, Pillow, ReportLab, Google Drive API e PyInstaller.

## Licença

Este projeto está sob a [Apache License 2.0](LICENSE).

**Autor:** [@leandroupdate](https://github.com/leandroupdate)