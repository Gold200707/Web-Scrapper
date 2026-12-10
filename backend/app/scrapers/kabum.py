import asyncio
import json
import re
from typing import List, Optional

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from app.core.resilience import with_resilience
from app.schemas.product import CategoryEnum, ConditionEnum, ScrapedProduct
from app.scrapers.base import BaseScraper


class KabumScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="KaBuM!")

    def _parse_brl_price(self, text: str) -> Optional[float]:
        if not text:
            return None
        match = re.search(r'(?:R\$\s*)?([\d\.]+,\d{2})', text)
        if not match:
            match = re.search(r'R\$\s*([\d\.,]+)', text)
        if not match:
            return None

        raw_p = match.group(1)
        clean_str = raw_p.replace('.', '').replace(',', '.')
        try:
            val = float(clean_str)
        except ValueError:
            return None
        return val if val >= 20.0 else None

    def _extract_json_effective_price(self, prod: dict) -> Optional[float]:
        """Prioriza preço promocional/com desconto em relação ao preço base."""
        candidates = [
            prod.get("priceWithDiscount"),
            prod.get("offerPrice"),
            prod.get("price"),
        ]
        for raw in candidates:
            if raw is None or isinstance(raw, bool):
                continue
            try:
                val = float(raw)
            except (TypeError, ValueError):
                continue
            if val >= 20.0:
                return val
        return None

    def _extract_card_effective_price(self, card: BeautifulSoup) -> Optional[float]:
        """Extrai o preço atual/promocional no card HTML evitando confundir com preço 'de'."""
        promo_selectors = [
            "[class*='priceCard']",
            "[class*='discountPrice']",
            "[class*='finalPrice']",
            "[class*='pixPrice']",
        ]
        for sel in promo_selectors:
            for el in card.select(sel):
                classes_str = " ".join(el.get("class") or []).lower()
                if "old" in classes_str or "line-through" in classes_str or "original" in classes_str:
                    continue
                parsed = self._parse_brl_price(el.get_text(" ", strip=True))
                if parsed is not None:
                    return parsed

        return self._parse_brl_price(card.get_text(" ", strip=True))

    def _scrape_sync(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        products: List[ScrapedProduct] = []
        max_items = limit if (limit and limit > 0) else float("inf")
        page_num = 1
        seen_ids = set()

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                channel="chrome",
                args=["--disable-blink-features=AutomationControlled"]
            )
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                viewport={"width": 1280, "height": 800}
            )
            page = context.new_page()

            try:
                while len(products) < max_items:
                    url = f"https://www.kabum.com.br/busca/{query.replace(' ', '-')}?page_number={page_num}&page_size=100"
                    print(f"[KaBuM Playwright] Acessando página {page_num}: {url}")

                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(2000)

                    content = page.content()
                    soup = BeautifulSoup(content, "html.parser")
                    page_added = 0

                    # 1. Tenta extrair dados via __NEXT_DATA__
                    next_data_script = soup.find("script", id="__NEXT_DATA__")
                    if next_data_script and next_data_script.string:
                        try:
                            raw_json = json.loads(next_data_script.string)
                            catalog_products = (
                                raw_json.get("props", {})
                                .get("pageProps", {})
                                .get("data", {})
                                .get("catalogServer", {})
                                .get("data", [])
                            )

                            for prod in catalog_products:
                                if len(products) >= max_items:
                                    break
                                try:
                                    ext_id = str(prod.get("code", ""))
                                    if not ext_id or ext_id in seen_ids:
                                        continue

                                    name = prod.get("name", "Sem título")
                                    price = self._extract_json_effective_price(prod)
                                    if price is None:
                                        continue

                                    slug = prod.get("friendlyUrl", "")
                                    product_url = f"https://www.kabum.com.br/produto/{ext_id}/{slug}" if ext_id else url

                                    image_url = prod.get("image", "")
                                    if image_url.startswith("//"):
                                        image_url = "https:" + image_url

                                    seen_ids.add(ext_id)
                                    products.append(
                                        ScrapedProduct(
                                            external_id=ext_id,
                                            title=name,
                                            price=price,
                                            currency="BRL",
                                            platform=self.platform_name,
                                            condition=ConditionEnum.NEW,
                                            category=category,
                                            location="Brasil",
                                            product_url=product_url,
                                            image_url=image_url
                                        )
                                    )
                                    page_added += 1
                                except Exception:
                                    continue
                        except Exception as json_err:
                            print(f"[KaBuM JSON Parse Error]: {json_err}")

                    # 2. Fallback HTML
                    if page_added == 0:
                        cards = soup.find_all("article", class_=re.compile(r'productCard', re.I)) or soup.find_all(
                            "div", class_=re.compile(r'productCard', re.I)
                        )
                        for card in cards:
                            if len(products) >= max_items:
                                break
                            try:
                                link_tag = card.find("a", href=True)
                                if not link_tag:
                                    continue

                                product_url = link_tag["href"]
                                if not product_url.startswith("http"):
                                    product_url = f"https://www.kabum.com.br{product_url}"

                                match_id = re.search(r'/produto/(\d+)', product_url)
                                external_id = match_id.group(1) if match_id else product_url.split("/")[-1]

                                if not external_id or external_id in seen_ids:
                                    continue

                                title_tag = card.find("span", class_=re.compile(r'nameCard', re.I)) or card.find("h2")
                                title = title_tag.text.strip() if title_tag else "Sem título"

                                price = self._extract_card_effective_price(card)
                                if price is None:
                                    continue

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
                                        image_url = f"https://www.kabum.com.br{image_url}"

                                seen_ids.add(external_id)
                                products.append(
                                    ScrapedProduct(
                                        external_id=str(external_id),
                                        title=title,
                                        price=price,
                                        currency="BRL",
                                        platform=self.platform_name,
                                        condition=ConditionEnum.NEW,
                                        category=category,
                                        location="Brasil",
                                        product_url=product_url,
                                        image_url=image_url
                                    )
                                )
                                page_added += 1
                            except Exception:
                                continue

                    if page_added == 0:
                        print(f"[KaBuM Playwright] Nenhum produto novo na pág {page_num}. Encerrando.")
                        break

                    page_num += 1

            except Exception as e:
                print(f"[KaBuM Scraper Error]: {e}")
            finally:
                browser.close()

        return products

    async def scrape(self, query: str, category: CategoryEnum, limit: Optional[int] = None) -> List[ScrapedProduct]:
        cb = self.circuit_breaker

        @with_resilience(timeout=240.0, max_retries=2, backoff_factor=1.0, circuit_breaker=cb)
        async def _execution():
            res = await asyncio.to_thread(self._scrape_sync, query, category, limit)
            cb.record_success()
            return res

        try:
            return await _execution()
        except Exception as e:
            print(f"[KaBuM! Resiliência] Falha tratada na raspagem: {e}")
            return []