import asyncio
import os
import re
from typing import List, Optional

from playwright.sync_api import sync_playwright

from app.core.resilience import with_resilience
from app.schemas.product import CategoryEnum, ConditionEnum, ScrapedProduct
from app.scrapers.base import BaseScraper


class OlxScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="OLX")

    def _parse_single_brl_amount(self, raw_val: str) -> Optional[float]:
        cleaned = raw_val.strip()
        if "," in cleaned:
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            parts = cleaned.split(".")
            if len(parts) > 1 and all(len(p) == 3 for p in parts[1:]):
                cleaned = "".join(parts)

        try:
            val = float(cleaned)
        except ValueError:
            return None
        return val if val >= 100.0 else None

    def _strip_installments(self, text: str) -> str:
        """Remove textos de parcelamento antes de extrair preços ou descontos."""
        cleaned = re.sub(
            r"(?:em\s+at[ée]\s+)?\d+\s*x\s*(?:de\s*)?(?:R\$\s*)?[\d\.,]+(?:\s*sem\s*juros)?",
            " ",
            text,
            flags=re.I,
        )
        return cleaned

    def _extract_discount_or_pix_prices(self, text: str) -> List[float]:
        """Busca valores associados a PIX, desconto ou pagamento à vista quando não há 'R$' explícito."""
        found: List[float] = []
        # Ex.: "PIX R$ 2.300" ou "2.300 no PIX" ou "à vista 2.250,00"
        for match in re.finditer(
            r"(?:\b(?:pix|à\s*vista|avista|desconto|promoc[aã]o)\b[^\d]{0,15}(?:R\$\s*)?([\d\.]+(?:,\d{2})?)|([\d\.]+(?:,\d{2})?)\s*(?:R\$)?[^\n\r]{0,15}\b(?:pix|à\s*vista|avista|desconto)\b)",
            text,
            flags=re.I,
        ):
            raw_num = match.group(1) or match.group(2)
            if raw_num:
                parsed = self._parse_single_brl_amount(raw_num)
                if parsed is not None:
                    found.append(parsed)
        return found

    def _parse_price_and_validate(self, text: str, title: str, price_hint: str = "") -> float:
        """
        Extrai o preço promocional/com desconto (incluindo PIX/à vista) na OLX,
        ignorando parcelas e anúncios simbólicos.
        """
        if not text and not price_hint:
            return 0.0

        title_lower = title.lower()
        if any(term in title_lower for term in ["descriç", "consult", "troca", "favor"]):
            return 0.0

        for candidate_source in (price_hint, text):
            if not candidate_source:
                continue

            no_installments = self._strip_installments(candidate_source)

            sanitized = re.sub(
                r"\b(?:de|antes)\s*R\$\s*[\d\.,]+(?=\s*(?:por|agora|\||R\$))",
                " ",
                no_installments,
                flags=re.I,
            )

            valid_prices: List[float] = []

            for raw_match in re.findall(r"R\$\s*([\d\.,]+)", sanitized):
                parsed = self._parse_single_brl_amount(raw_match)
                if parsed is not None and parsed not in valid_prices:
                    valid_prices.append(parsed)

            for pix_val in self._extract_discount_or_pix_prices(no_installments):
                if pix_val not in valid_prices:
                    valid_prices.append(pix_val)

            if valid_prices:
                # Entre os preços à vista/promocionais do card, o menor reflete desconto/PIX
                return min(valid_prices)

        return 0.0

    def _clean_image_url(self, raw_url: str) -> str:
        """Valida e limpa a URL da imagem da OLX, retornando string vazia se inválida."""
        if not raw_url or not isinstance(raw_url, str):
            return ""

        raw_url = raw_url.strip()
        if raw_url.startswith("data:image") or len(raw_url) < 10:
            return ""

        if raw_url.startswith("//"):
            raw_url = "https:" + raw_url
        elif raw_url.startswith("/"):
            raw_url = f"https://www.olx.com.br{raw_url}"

        if "olx.com.br" in raw_url or "olxcdn.com" in raw_url or raw_url.startswith("http"):
            return raw_url

        return ""

    def _scrape_sync(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        products: List[ScrapedProduct] = []
        encoded_query = query.replace(" ", "%20")
        max_items = limit if (limit and limit > 0) else float("inf")
        seen_ids = set()
        page_num = 1

        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe"),
        ]
        chrome_executable = next((path for path in chrome_paths if os.path.exists(path)), None)

        with sync_playwright() as p:
            launch_kwargs = {
                "headless": True,
                "args": [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                ],
            }

            if chrome_executable:
                launch_kwargs["executable_path"] = chrome_executable

            browser = p.chromium.launch(**launch_kwargs)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                locale="pt-BR",
                viewport={"width": 1280, "height": 800},
            )
            browser_page = context.new_page()

            try:
                while len(products) < max_items and page_num <= 3:
                    url = f"https://www.olx.com.br/brasil?q={encoded_query}&o={page_num}&sf=1"
                    print(f"[OLX Chrome Playwright] Paginando (Página {page_num}): {url}")

                    browser_page.goto(url, wait_until="domcontentloaded", timeout=40000)
                    browser_page.wait_for_timeout(4000)

                    for i in range(5):
                        browser_page.evaluate(f"window.scrollTo(0, {(i + 1) * 700});")
                        browser_page.wait_for_timeout(1200)

                    raw_items = browser_page.evaluate(r"""() => {
                        const results = [];
                        const seenHrefs = new Set();

                        const adLinks = Array.from(document.querySelectorAll('a[href]')).filter(a => {
                            const href = a.getAttribute('href') || '';
                            if (!href || href.includes('search') || href.includes('login') || href.includes('anunciar') || href.includes('myaccount')) {
                                return false;
                            }
                            return /-\d{7,}(?:\?|$)/.test(href) || /\/\d{7,}(?:\?|$)/.test(href);
                        });

                        adLinks.forEach(link => {
                            const href = link.getAttribute('href') || '';
                            if (seenHrefs.has(href)) return;
                            seenHrefs.add(href);

                            let card = link;
                            for (let depth = 0; depth < 6; depth++) {
                                if (!card.parentElement) break;
                                const parent = card.parentElement;
                                const nestedAdLinks = parent.querySelectorAll('a[href*="-"]').length;
                                if (nestedAdLinks > 4) break;
                                card = parent;
                            }

                            const titleEl = card.querySelector('h2, h3, [data-ds-component="DS-Text"]');
                            const title = titleEl ? titleEl.innerText.trim() : (link.getAttribute('title') || link.innerText.trim() || '');
                            if (!title || title.length < 5) return;

                            let priceHint = '';
                            const priceEls = card.querySelectorAll('[data-testid*="price"], [class*="price"], p, span, h3');
                            for (const el of priceEls) {
                                if (el.closest('h2')) continue;
                                const txt = (el.innerText || '').trim();
                                if ((txt.includes('R$') || /pix|vista|desconto/i.test(txt)) && txt.length <= 100) {
                                    priceHint = priceHint ? `${priceHint} | ${txt}` : txt;
                                }
                            }

                            const fullText = card.innerText || '';

                            let imgUrl = '';
                            const mediaEls = card.querySelectorAll('img, source');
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

                            if (!imgUrl) {
                                const bgEls = card.querySelectorAll('[style*="background"]');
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
                                priceHint: priceHint,
                                image: imgUrl
                            });
                        });

                        return results;
                    }""")

                    page_added = 0
                    for item in raw_items:
                        if len(products) >= max_items:
                            break

                        try:
                            product_url = item["url"]
                            if not product_url.startswith("http"):
                                product_url = f"https://www.olx.com.br{product_url}"

                            match_id = re.search(r"-(\d+)(?:\?|$)", product_url) or re.search(r"/(\d+)(?:\?|$)", product_url)
                            if not match_id:
                                continue

                            ext_id = match_id.group(1)
                            if ext_id in seen_ids:
                                continue
                            seen_ids.add(ext_id)

                            title = item["title"]
                            price = self._parse_price_and_validate(
                                item["text"],
                                title,
                                price_hint=item.get("priceHint", ""),
                            )
                            if price <= 0:
                                continue

                            image_url = self._clean_image_url(item["image"])

                            products.append(
                                ScrapedProduct(
                                    external_id=ext_id,
                                    title=title,
                                    price=price,
                                    currency="BRL",
                                    platform=self.platform_name,
                                    condition=ConditionEnum.USED,
                                    category=category,
                                    location="Brasil",
                                    product_url=product_url,
                                    image_url=image_url,
                                )
                            )
                            page_added += 1
                        except Exception as item_err:
                            print(f"[OLX Item Error]: {item_err}")
                            continue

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