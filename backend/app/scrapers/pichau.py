import re
import asyncio
import os
from typing import List, Optional
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from app.schemas.product import ScrapedProduct, CategoryEnum, ConditionEnum
from app.scrapers.base import BaseScraper
from app.core.resilience import with_resilience


class PichauScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="Pichau")

    def _clean_price(self, text: str) -> float:
        """Extrai e converte estritamente o preço real do produto, ignorando parcelas."""
        if not text:
            return 0.0

        clean_text = re.sub(r'\d+x\s*(?:de)?', '', text, flags=re.I)
        matches = re.findall(r'(?:R\$\s*)?([\d\.]+,\d{2})', clean_text)
        if not matches:
            matches = re.findall(r'R\$\s*([\d\.,]+)', clean_text)

        if not matches:
            return 0.0

        valid_prices = []
        for m in matches:
            val_str = m.replace('.', '').replace(',', '.')
            try:
                val = float(val_str)
                if val >= 100.0:  # Hardware real custa mais de R$ 100
                    valid_prices.append(val)
            except ValueError:
                continue

        return max(valid_prices) if valid_prices else 0.0

    def _scrape_sync(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        products: List[ScrapedProduct] = []
        max_items = limit if (limit and limit > 0) else float("inf")
        seen_ids = set()
        page_num = 1

        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe")
        ]
        chrome_executable = next((path for path in chrome_paths if os.path.exists(path)), None)

        with sync_playwright() as p:
            launch_kwargs = {
                "headless": True,
                "args": [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage"
                ]
            }

            if chrome_executable:
                launch_kwargs["executable_path"] = chrome_executable

            browser = p.chromium.launch(**launch_kwargs)
            
            # O viewport é configurado corretamente aqui no new_context
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                locale="pt-BR",
                viewport={"width": 1280, "height": 800}
            )
            page = context.new_page()

            try:
                while len(products) < max_items:
                    search_url = f"https://www.pichau.com.br/search?q={query.replace(' ', '%20')}&page={page_num}"
                    print(f"[Pichau Chrome Playwright] Acessando página {page_num}: {search_url}")
                    
                    page.goto(search_url, wait_until="domcontentloaded", timeout=40000)
                    page.wait_for_timeout(3000)

                    page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2);")
                    page.wait_for_timeout(1500)

                    content = page.content()
                    soup = BeautifulSoup(content, "html.parser")
                    
                    cards = soup.select("a[href*='/']")
                    page_added = 0

                    for card in cards:
                        if len(products) >= max_items:
                            break

                        href = card.get("href", "")
                        if not href or href == "/" or "search" in href or "cart" in href or "login" in href:
                            continue

                        title_tag = card.find(["h2", "h3"]) or card.find(class_=re.compile(r'title|name', re.I))
                        if not title_tag:
                            continue

                        title = title_tag.text.strip()
                        if not title or len(title) < 5:
                            continue

                        card_text = card.get_text(separator=" ", strip=True)
                        price = self._clean_price(card_text)

                        if price < 100.0:
                            continue

                        product_url = href if href.startswith("http") else f"https://www.pichau.com.br{href}"
                        ext_id = product_url.split("/")[-1].split("?")[0]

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
                                image_url = f"https://www.pichau.com.br{image_url}"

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
                                image_url=image_url if image_url and not image_url.startswith("data:") else None
                            )
                        )
                        page_added += 1

                    if page_added == 0:
                        print(f"[Pichau Chrome Playwright] Nenhum produto encontrado na página {page_num}. Fim da paginação.")
                        break

                    page_num += 1

            except Exception as e:
                print(f"[Pichau Chrome Playwright Exception]: {e}")
            finally:
                browser.close()

        print(f"[Pichau Chrome Playwright] Coletados um total de {len(products)} produtos para: '{query}'")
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
            print(f"[Pichau Resiliência] Falha tratada na raspagem: {e}")
            return []