import asyncio
import re
from typing import List, Optional

from bs4 import BeautifulSoup
from curl_cffi import requests

from app.core.resilience import with_resilience
from app.schemas.product import CategoryEnum, ConditionEnum, ScrapedProduct
from app.scrapers.base import BaseScraper


class TerabyteScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="Terabyte")

    def _parse_brl_price(self, text: str) -> Optional[float]:
        if not text:
            return None
        match = re.search(r"(?:R\$\s*)?([\d\.]+,\d{2})", text)
        if not match:
            match = re.search(r"R\$\s*([\d\.,]+)", text)
        if not match:
            return None

        raw_p = match.group(1)
        clean_str = raw_p.replace(".", "").replace(",", ".")
        try:
            val = float(clean_str)
        except ValueError:
            return None
        return val if val >= 20.0 else None

    def _extract_current_price(self, card: BeautifulSoup) -> Optional[float]:
        """Extrai o preço promocional/atual evitando preços riscados ou de tabela."""
        price_tag = card.select_one(".val-box, .price, div[class*='price'], span[class*='price']")
        if price_tag:
            # Remove trechos explicitamente riscados ou de preço anterior antes de ler o valor
            for struck in price_tag.select("s, del, strike, [class*='old'], [class*='strike'], [class*='previous']"):
                struck.decompose()
            parsed = self._parse_brl_price(price_tag.get_text(" ", strip=True))
            if parsed is not None:
                return parsed

        card_text = card.get_text(" ", strip=True)
        sanitized = re.sub(
            r"\b(?:de|antes)\s*R\$\s*[\d\.]+(?:,\d{2})?(?=\s*(?:por|à\s*vista|pix|R\$))",
            " ",
            card_text,
            flags=re.I,
        )
        return self._parse_brl_price(sanitized) or self._parse_brl_price(card_text)

    def _scrape_sync(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        products: List[ScrapedProduct] = []
        max_items = limit if (limit and limit > 0) else float("inf")
        encoded_query = query.replace(" ", "+")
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
                    timeout=20,
                )

                if response.status_code != 200:
                    print(f"[Terabyte CurlCffi] Página {page_num} retornou status {response.status_code}. Fim da paginação.")
                    break

                content = response.text
                soup = BeautifulSoup(content, "html.parser")

                initial_count = len(products)

                cards = soup.select(".p-item") or soup.select(".product-item") or soup.select("div[class*='item']")

                for card in cards:
                    if len(products) >= max_items:
                        break

                    link_tag = card.find("a", href=True)
                    if not link_tag:
                        continue

                    product_url = link_tag.get("href", "")
                    if not product_url or "produto" not in product_url:
                        continue

                    if not product_url.startswith("http"):
                        product_url = f"https://www.terabyteshop.com.br{product_url}"

                    title_tag = card.find(["a", "h2", "h3"], class_=re.compile(r"title|name", re.I)) or card.find("img", alt=True)
                    title = ""
                    if title_tag:
                        title = title_tag.text.strip() or title_tag.get("alt", "").strip()

                    if not title:
                        continue

                    price = self._extract_current_price(card)
                    if price is None:
                        continue

                    ext_id = product_url.split("/produto/")[-1].split("/")[0] if "/produto/" in product_url else product_url.split("/")[-1]

                    if ext_id in seen_ids:
                        continue
                    seen_ids.add(ext_id)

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
                            currency="BRL",
                            platform=self.platform_name,
                            condition=ConditionEnum.NEW,
                            category=category,
                            location="Brasil",
                            product_url=product_url,
                            image_url=image_url,
                        )
                    )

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