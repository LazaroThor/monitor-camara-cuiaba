import json
import os
import requests
from bs4 import BeautifulSoup

# URL já filtrada diretamente para o Executivo Municipal (autor=8032)
URL = "https://legislativo.camaracuiaba.mt.gov.br/spl/consulta-producao.aspx?autor=8032"
BASE_URL = "https://legislativo.camaracuiaba.mt.gov.br/spl/"
ARQUIVO_VISTOS = "vistos.json"

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

def carregar_vistos():
    if os.path.exists(ARQUIVO_VISTOS):
        with open(ARQUIVO_VISTOS, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def salvar_vistos(vistos):
    with open(ARQUIVO_VISTOS, "w", encoding="utf-8") as f:
        json.dump(sorted(list(vistos)), f, indent=2, ensure_ascii=False)

def enviar_telegram(mensagem):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram não configurado. Mensagem que seria enviada:\n", mensagem)
        return
    url_api = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": mensagem,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    resp = requests.post(url_api, data=payload, timeout=15)
    resp.raise_for_status()

def buscar_projetos():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    resp = requests.get(URL, headers=headers, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    itens = soup.select(".kt-widget5__item")
    projetos = []

    for item in itens:
        tag_titulo = item.select_one("a.kt-widget5__title")
        tag_desc = item.select_one("a.kt-widget5__desc")
        if not tag_titulo:
            continue

        titulo = tag_titulo.get_text(" ", strip=True)
        ementa = tag_desc.get_text(" ", strip=True) if tag_desc else ""
        href = tag_titulo.get("href", "")
        link = BASE_URL + href if href and not href.startswith("http") else href

        # O ID único fica no botão ACOMPANHE (ex: <a id="571512" ...>)
        tag_id = item.select_one("a.fancybox")
        proj_id = tag_id.get("id") if tag_id else href

        projetos.append({
            "id": str(proj_id),
            "titulo": titulo,
            "ementa": ementa,
            "link": link,
        })

    return projetos

def main():
    vistos = carregar_vistos()
    primeira_execucao = len(vistos) == 0

    projetos = buscar_projetos()
    print(f"Encontrados {len(projetos)} projetos na página.")

    novos = [p for p in projetos if p["id"] not in vistos]

    if primeira_execucao:
        print("Primeira execução: salvando projetos atuais sem enviar spam.")
        for p in projetos:
            vistos.add(p["id"])
        salvar_vistos(vistos)
        return

    if not novos:
        print("Nenhum projeto novo do Executivo Municipal.")
        return

    print(f"{len(novos)} projeto(s) novo(s) encontrado(s)!")
    for p in reversed(novos):
        msg = (
            f"<b>🏛️ Novo Projeto da Prefeitura de Cuiabá</b>\n\n"
            f"<b>{p['titulo']}</b>\n"
            f"{p['ementa']}\n\n"
            f"<a href='{p['link']}'>🔗 Ver processo na Câmara</a>"
        )
        enviar_telegram(msg)
        vistos.add(p["id"])

    salvar_vistos(vistos)

if __name__ == "__main__":
    main()
