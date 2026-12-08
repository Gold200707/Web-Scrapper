import json
import re
import asyncio
from typing import List, Optional
from bs4 import BeautifulSoup
from curl_cffi import requests

from app.schemas.product import ScrapedProduct, CategoryEnum, ConditionEnum
from app.scrapers.base import BaseScraper
from app.core.resilience import with_resilience


class TerabyteScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="Terabyte")

    def _scrape_sync(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        products: List[ScrapedProduct] = []
        max_items = limit if (limit and limit > 0) else float("inf")
        encoded_query = query.replace(' ', '+')
        seen_ids = set()

        headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "accept-language": "pt-BR,pt;q=0.9",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "sec-ch-ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "none",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
        }

        page_num = 1

        try:
            while True:
                if len(products) >= max_items:
                    break

                url = f"https://www.terabyteshop.com.br/busca?str={encoded_query}&p={page_num}"
                print(f"[Terabyte CurlCffi] Acessando página {page_num}: {url}")
                
                response = requests.get(
                    url,
                    headers=headers,
                    impersonate="chrome124",
                    timeout=20
                )

                if response.status_code != 200:
                    print(f"[Terabyte CurlCffi] Página {page_num} retornou status {response.status_code}. Fim da paginação.")
                    break

                content = response.text
                soup = BeautifulSoup(content, "html.parser")
                
                initial_count = len(products)

                # Seleção dos cards de produtos na Terabyte
                cards = soup.select(".p-item") or soup.select(".product-item") or soup.select("div[class*='item']")

                for card in cards:
                    if len(products) >= max_items:
                        break

                    # Encontrar link e título
                    link_tag = card.find("a", href=True)
                    if not link_tag:
                        continue
                    
                    product_url = link_tag.get("href", "")
                    if not product_url or "produto" not in product_url:
                        continue

                    if not product_url.startswith("http"):
                        product_url = f"https://www.terabyteshop.com.br{product_url}"

                    title_tag = card.find(["a", "h2", "h3"], class_=re.compile(r'title|name', re.I)) or card.find("img", alt=True)
                    title = ""
                    if title_tag:
                        title = title_tag.text.strip() or title_tag.get("alt", "").strip()

                    if not title:
                        continue

                    # --- CORREÇÃO DE PREÇO BLINDADA ---
                    # Tenta procurar a tag específica de preço da Terabyte para evitar apanhar valores errados/parcelas
                    price_tag = card.select_one(".val-box, .price, div[class*='price'], span[class*='price']")
                    price_text = price_tag.get_text(separator=" ", strip=True) if price_tag else card.get_text(separator=" ", strip=True)
                    
                    # Procura padrões monetários válidos (ex: R$ 1.799,99 ou 1799,99)
                    price_match = re.search(r'(?:R\$\s*)?([\d\.]+,\d{2})', price_text)
                    if not price_match:
                        price_match = re.search(r'R\$\s*([\d\.,]+)', price_text)

                    if not price_match:
                        continue

                    raw_p = price_match.group(1)
                    # Limpeza rigorosa do formato brasileiro (remove pontos de milhar e troca vírgula por ponto)
                    clean_str = raw_p.replace('.', '').replace(',', '.')
                    
                    try:
                        price = float(clean_str)
                    except ValueError:
                        continue

                    # Filtro de segurança: Placas de vídeo ou hardware não custam menos que 20 reais
                    if price < 20.0:
                        continue

                    ext_id = product_url.split("/produto/")[-1].split("/")[0] if "/produto/" in product_url else product_url.split("/")[-1]

                    if ext_id in seen_ids:
                        continue
                    seen_ids.add(ext_id)

                    # --- CORREÇÃO DE IMAGEM ROBUSTA ---
                    img_tag = card.find("img")
                    image_url = ""
                    if img_tag:
                        image_url = (
                            img_tag.get("data-src")
                            or img_tag.get("data-original")
                            or img_tag.get("data-lazy-src")
                            or img_tag.get("src")
                            or ""
                        )
                        if image_url.startswith("//"):
                            image_url = "https:" + image_url
                        elif image_url.startswith("/"):
                            image_url = f"https://www.terabyteshop.com.br{image_url}"

                    products.append(
                        ScrapedProduct(
                            external_id=str(ext_id),
                            title=title,
                            price=price,
                            platform=self.platform_name,
                            condition=ConditionEnum.NEW,
                            category=category,
                            location="Brasil",
                            product_url=product_url,
                            image_url=image_url
                        )
                    )

                # Critério de parada: se a página atual não adicionou novos itens, encerra o loop
                if len(products) == initial_count:
                    print(f"[Terabyte CurlCffi] Nenhum produto novo encontrado na página {page_num}. Fim da paginação.")
                    break

                page_num += 1

        except Exception as e:
            print(f"[Terabyte CurlCffi Exception]: {e}")

        print(f"[Terabyte CurlCffi] Coletados um total de {len(products)} produtos em {page_num} página(s) para: '{query}'")
        return products

    async def scrape(self, query: str, category: CategoryEnum, limit: Optional[int] = None) -> List[ScrapedProduct]:
        cb = self.circuit_breaker

        @with_resilience(timeout=180.0, max_retries=2, backoff_factor=1.0, circuit_breaker=cb)
        async def _execution():
            res = await asyncio.to_thread(self._scrape_sync, query, category, limit)
            cb.record_success()
            return res

        try:
            return await _execution()
        except Exception as e:
            print(f"[Terabyte Resiliência] Falha tratada na raspagem: {e}")
            return []