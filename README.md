# Criador de Grade de Fotos

![Interface do Criador de Grade de Fotos v6](screenshots/interface-v6.png)

Aplicativo para Windows que organiza fotografias e cria grades para impressão, com presets, pré-visualização e exportação em lote.

## Versões

- **v6.0.0 (atual):** nova interface e recursos de presets, composição de grades verticais/horizontais, exportações JPEG/PDF e integração com Google Drive.
- **v5.0.0:** versão anterior, mantida no histórico e nas Releases.
- **v4.0.0:** versão anterior, mantida nas Releases.

## Baixar

Acesse [Releases](https://github.com/leandroupdate/Cria-a-Grade-de-Fotos/releases) e escolha:
- **Criador.de.Grade.de.Fotos.V6.exe:** versão padrão.
- **Criador.de.Grade.de.Fotos.V6.OAuth.exe:** versão que permite a cada usuário autorizar sua própria conta Google para o Drive.

## Código-fonte

O código da versão atual está no arquivo Cria a Grade de Fotos v6.py. O código das versões anteriores foi mantido para consulta.

## Executar pelo código-fonte

Requisitos: Windows e Python 3.14 (ou compatível).

Instale as dependências com:
py -m pip install ttkbootstrap Pillow reportlab google-api-python-client google-auth-httplib2 google-auth-oauthlib

Execute com:
py ".\Cria a Grade de Fotos v6.py"

O suporte ao renderizador Direct2D é opcional; quando disponível, o aplicativo pode utilizá-lo.

## Tecnologias

- Python
- Tkinter / ttkbootstrap
- Pillow
- ReportLab
- Google Drive API (integração opcional com OAuth)

## Licença

Este projeto está sob a [Apache License 2.0](LICENSE).

**Autor:** [@leandroupdate](https://github.com/leandroupdate)
