import re
import asyncio
import os
from typing import List, Optional
from playwright.sync_api import sync_playwright

from app.schemas.product import ScrapedProduct, CategoryEnum, ConditionEnum
from app.scrapers.base import BaseScraper
from app.core.resilience import with_resilience


class OlxScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="OLX")

    def _parse_price_and_validate(self, text: str, title: str) -> float:
        """Valida o preço e descarta anúncios simbólicos ou valores irreais de hardware."""
        if not text:
            return 0.0
        
        match = re.search(r'R\$\s*([\d\.,]+)', text)
        if not match:
            return 0.0

        raw_val = match.group(1).strip()

        if ',' in raw_val:
            raw_val = raw_val.replace('.', '').replace(',', '.')
        else:
            parts = raw_val.split('.')
            if len(parts) > 1 and all(len(p) == 3 for p in parts[1:]):
                raw_val = "".join(parts)

        try:
            val = float(raw_val)
            if val < 100.0:
                return 0.0
                
            title_lower = title.lower()
            if any(term in title_lower for term in ["descriç", "consult", "troca", "favor"]):
                return 0.0

            return val
        except ValueError:
            return 0.0

    def _clean_image_url(self, raw_url: str) -> Optional[str]:
        """Valida e limpa a URL da imagem da OLX."""
        if not raw_url or not isinstance(raw_url, str):
            return None
        
        raw_url = raw_url.strip()
        if raw_url.startswith("data:image") or len(raw_url) < 10:
            return None

        if raw_url.startswith("//"):
            raw_url = "https:" + raw_url
        elif raw_url.startswith("/"):
            raw_url = f"https://www.olx.com.br{raw_url}"

        if "olx.com.br" in raw_url or "olxcdn.com" in raw_url or raw_url.startswith("http"):
            return raw_url

        return None

    def _scrape_sync(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        products: List[ScrapedProduct] = []
        encoded_query = query.replace(' ', '%20')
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
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                locale="pt-BR",
                viewport={"width": 1280, "height": 800}
            )
            browser_page = context.new_page()

            try:
                while len(products) < max_items and page_num <= 3:
                    url = f"https://www.olx.com.br/brasil?q={encoded_query}&o={page_num}&sf=1"
                    print(f"[OLX Chrome Playwright] Paginando (Página {page_num}): {url}")

                    browser_page.goto(url, wait_until="domcontentloaded", timeout=40000)
                    browser_page.wait_for_timeout(4000)

                    for i in range(4):
                        browser_page.evaluate(f"window.scrollTo(0, {(i + 1) * 600});")
                        browser_page.wait_for_timeout(1500)

                    # Varredura aprimorada que captura qualquer atributo de mídia válido no card
                    raw_items = browser_page.evaluate(r"""() => {
                        const results = [];
                        const cards = document.querySelectorAll('a[href*="/"]');
                        
                        cards.forEach(card => {
                            const href = card.getAttribute('href') || '';
                            if (!href || href === '/' || href.includes('search') || href.includes('cart') || href.includes('login') || href.includes('anunciar') || href.includes('myaccount')) return;
                            
                            const container = card.closest('section') || card.closest('li') || card.parentElement;
                            if (!container) return;

                            const titleEl = container.querySelector('h2, h3, [data-ds-component="DS-Text"]');
                            const title = titleEl ? titleEl.innerText.trim() : (card.getAttribute('title') || '');
                            if (!title || title.length < 5) return;

                            const fullText = container.innerText || '';

                            let imgUrl = '';
                            
                            // 1. Procura em todas as tags img e source
                            const mediaEls = container.querySelectorAll('img, source');
                            for (const el of mediaEls) {
                                const srcset = el.getAttribute('srcset') || el.getAttribute('data-srcset') || '';
                                if (srcset) {
                                    const parts = srcset.split(',');
                                    for (const p of parts) {
                                        const candidate = p.trim().split(' ')[0];
                                        if (candidate && candidate.startsWith('http') && !candidate.includes('data:image')) {
                                            imgUrl = candidate;
                                            break;
                                        }
                                    }
                                }
                                if (imgUrl) break;

                                const src = el.getAttribute('src') || el.getAttribute('data-src') || el.getAttribute('data-original') || el.getAttribute('data-lazy-src') || '';
                                if (src && src.startsWith('http') && !src.includes('data:image')) {
                                    imgUrl = src;
                                    break;
                                }
                            }

                            // 2. Procura em estilos de background
                            if (!imgUrl) {
                                const bgEls = container.querySelectorAll('[style*="background"]');
                                for (const bg of bgEls) {
                                    const style = bg.getAttribute('style') || '';
                                    const match = style.match(/url\((['"]?)(.*?)\1\)/);
                                    if (match && match[2].startsWith('http') && !match[2].includes('data:image')) {
                                        imgUrl = match[2];
                                        break;
                                    }
                                }
                            }

                            results.push({
                                url: href,
                                title: title,
                                text: fullText,
                                image: imgUrl
                            });
                        });
                        return results;
                    }""")

                    page_added = 0
                    for item in raw_items:
                        if len(products) >= max_items:
                            break

                        product_url = item["url"]
                        if not product_url.startswith("http"):
                            product_url = f"https://www.olx.com.br{product_url}"

                        match_id = re.search(r'-(\d+)(?:\?|$)', product_url) or re.search(r'/(\d+)(?:\?|$)', product_url)
                        if not match_id:
                            continue

                        ext_id = match_id.group(1)
                        if ext_id in seen_ids:
                            continue
                        seen_ids.add(ext_id)

                        title = item["title"]
                        price = self._parse_price_and_validate(item["text"], title)
                        if price <= 0:
                            continue

                        raw_img = item["image"]
                        image_url = self._clean_image_url(raw_img)
                        
                        # LOG DE DIAGNÓSTICO PARA VERMOS O QUE ESTÁ A ACONTECER COM A IMAGEM
                        print(f"[OLX DEBUG IMAGEM] Título: {title[:30]}... | Raw: {raw_img} | Limpa: {image_url}")

                        products.append(
                            ScrapedProduct(
                                external_id=ext_id,
                                title=title,
                                price=price,
                                platform=self.platform_name,
                                condition=ConditionEnum.USED,
                                category=category,
                                location="Brasil",
                                product_url=product_url,
                                image_url=image_url
                            )
                        )
                        page_added += 1

                    if page_added == 0:
                        print(f"[OLX Chrome Playwright] Nenhum produto novo na página {page_num}.")
                        break

                    page_num += 1

            except Exception as e:
                print(f"[OLX Chrome Playwright Exception]: {e}")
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
            print(f"[OLX Resiliência] Falha tratada na raspagem: {e}")
            return []