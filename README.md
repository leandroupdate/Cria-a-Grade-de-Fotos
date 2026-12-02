# Cria a Grade de Fotos

![Interface do Gerador de Grades e Banners](screenshots/interface.png)

Aplicativo para Windows que organiza fotografias e cria grades para impressão de banners, com personalização e exportação.

## Versões disponíveis

- **v5.0.0 (mais recente):** código-fonte Python e executável para Windows disponíveis na página de Releases.
- **v4.0.0:** versão anterior, mantida na página de Releases.

## Funcionalidades

- Criação de grades de fotos otimizadas para impressão.
- Opções de traçado e borda ao redor das fotos.
- Recorte automático e ajustes manuais da última grade por tamanho.
- Inclusão e personalização de textos e informações nas fotos.
- Exportação em lote de grades em JPG.
- Exportação de PDFs combinados ou individuais.
- Pré-visualização e ajustes do layout.

## Baixar e instalar

Acesse [Releases](https://github.com/leandroupdate/Cria-a-Grade-de-Fotos/releases) e baixe o arquivo executável da versão desejada. Para a versão 5, use **Cria a Grade de Fotos v5.exe**.

O código-fonte da versão 5 também está disponível neste repositório em `Cria a Grade de Fotos v5.py`.

## Executar pelo código-fonte

Requisitos: Windows e Python 3.

Instale as bibliotecas necessárias:

```powershell
py -m pip install ttkbootstrap Pillow reportlab
```

Execute:

```powershell
py ".\Cria a Grade de Fotos v5.py"
```

## Tecnologias

- Python
- Tkinter / ttkbootstrap
- Pillow
- ReportLab

## Contribuições

Sugestões, relatos de problemas e melhorias são bem-vindos. Consulte [CONTRIBUTING.md](CONTRIBUTING.md) antes de abrir uma Issue ou Pull Request.

## Licença

Este projeto está sob a [Apache License 2.0](LICENSE).

**Autor:** [@leandroupdate](https://github.com/leandroupdate)
