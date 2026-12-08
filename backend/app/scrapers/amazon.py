import re
import asyncio
from typing import List, Optional
from bs4 import BeautifulSoup
from curl_cffi import requests

from app.schemas.product import ScrapedProduct, CategoryEnum, ConditionEnum
from app.scrapers.base import BaseScraper
from app.core.resilience import with_resilience


class AmazonScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="Amazon")
        self.base_url = "https://www.amazon.com.br"

    def _scrape_sync(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        products: List[ScrapedProduct] = []
        max_items = limit if (limit and limit > 0) else float("inf")
        page_num = 1
        seen_ids = set()
        
        headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "accept-language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }

        try:
            while len(products) < max_items:
                search_url = f"https://www.amazon.com.br/s?k={query.replace(' ', '+')}&page={page_num}"
                print(f"[Amazon CurlCffi] Acessando página {page_num}: {search_url}")
                
                response = requests.get(search_url, headers=headers, impersonate="chrome124", timeout=20)
                
                if response.status_code != 200:
                    print(f"[Amazon CurlCffi] Status {response.status_code} na página {page_num}. Fim da paginação.")
                    break

                soup = BeautifulSoup(response.text, "html.parser")
                product_cards = soup.select("div.s-result-item[data-component-type='s-search-result']")

                if not product_cards:
                    print(f"[Amazon CurlCffi] Nenhum card encontrado na página {page_num}. Fim da paginação.")
                    break

                page_added = 0
                for card in product_cards:
                    if len(products) >= max_items:
                        break
                    try:
                        title_elem = card.select_one("h2 a span, h2 span")
                        if not title_elem:
                            continue
                        title = title_elem.get_text(strip=True)

                        link_elem = card.select_one("h2 a.a-link-normal, a.a-link-normal.s-no-outline")
                        if not link_elem or not link_elem.get("href"):
                            continue
                        
                        href = link_elem["href"]
                        product_url = href if href.startswith("http") else f"{self.base_url}{href}"

                        ext_id = product_url.split("/dp/")[-1].split("/")[0].split("?")[0] if "/dp/" in product_url else product_url
                        if not ext_id or ext_id in seen_ids:
                            continue
                        seen_ids.add(ext_id)

                        # --- CORREÇÃO DE PREÇO BLINDADA ---
                        price_elem = card.select_one("span.a-price span.a-offscreen")
                        if not price_elem:
                            continue
                        
                        price_str = price_elem.get_text(strip=True)
                        price_match = re.search(r'(?:R\$\s*)?([\d\.]+,\d{2})', price_str)
                        if not price_match:
                            price_match = re.search(r'R\$\s*([\d\.,]+)', price_str)

                        if not price_match:
                            continue

                        raw_p = price_match.group(1)
                        clean_str = raw_p.replace('.', '').replace(',', '.')

                        try:
                            price = float(clean_str)
                        except ValueError:
                            continue

                        # Filtro de segurança contra valores irreais
                        if price < 20.0:
                            continue

                        # --- CORREÇÃO DE IMAGEM ROBUSTA ---
                        img_elem = card.select_one("img.s-image")
                        image_url = ""
                        if img_elem:
                            image_url = (
                                img_elem.get("data-src")
                                or img_elem.get("data-original")
                                or img_elem.get("data-lazy-src")
                                or img_elem.get("src")
                                or ""
                            )
                            if image_url.startswith("//"):
                                image_url = "https:" + image_url
                            elif image_url.startswith("/"):
                                image_url = f"{self.base_url}{image_url}"

                        products.append(
                            ScrapedProduct(
                                external_id=ext_id,
                                title=title,
                                price=price,
                                currency="BRL",
                                product_url=product_url,
                                image_url=image_url if image_url else None,
                                platform=self.platform_name,
                                condition=ConditionEnum.NEW,
                                category=category
                            )
                        )
                        page_added += 1

                    except Exception:
                        continue

                if page_added == 0:
                    print(f"[Amazon CurlCffi] Nenhum produto novo na página {page_num}. Fim da paginação.")
                    break

                page_num += 1

        except Exception as e:
            print(f"[Amazon CurlCffi Exception]: {e}")

        print(f"[Amazon CurlCffi] Coletados um total de {len(products)} produtos em {page_num - 1} página(s).")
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
            print(f"[Amazon Resiliência] Falha: {e}")
            return []

    async def search(self, query: str, category: CategoryEnum = CategoryEnum.HARDWARE, limit: Optional[int] = None) -> List[ScrapedProduct]:
        return await self.scrape(query=query, category=category, limit=limit)