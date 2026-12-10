import asyncio
import os
import re
import time
import urllib.parse
from typing import List, Optional

from curl_cffi import requests as cffi_requests
from playwright.sync_api import Locator, sync_playwright

from app.core.resilience import with_resilience
from app.schemas.product import CategoryEnum, ConditionEnum, ScrapedProduct
from app.scrapers.base import BaseScraper


class MercadoLivreScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="Mercado Livre")

    def _normalize_url(self, url: str) -> str:
        if not url:
            return ""
        parsed = urllib.parse.urlparse(url.strip())
        return urllib.parse.urlunparse((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", "", ""))

    def _normalize_title_key(self, title: str, price: float) -> tuple[str, float]:
        clean_title = re.sub(r"\s+", " ", (title or "").strip().lower())
        return (clean_title, round(float(price), 2))

    def _parse_brl_price(self, text: str) -> Optional[float]:
        if not text:
            return None

        match = re.search(r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})*,\d{2})", text)
        if match:
            clean_str = match.group(1).replace(".", "").replace(",", ".")
            try:
                val = float(clean_str)
            except ValueError:
                return None
        else:
            match_thousands = re.search(r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})+)", text)
            if match_thousands:
                clean_str = match_thousands.group(1).replace(".", "")
                try:
                    val = float(clean_str)
                except ValueError:
                    return None
            else:
                match_simple = re.search(r"R\$\s*(\d{2,5})\b", text)
                if not match_simple:
                    return None
                try:
                    val = float(match_simple.group(1))
                except ValueError:
                    return None

        if not (20.0 <= val <= 35000.0):
            return None

        return val

    def _extract_current_price(self, card: Locator) -> Optional[float]:
        """
        Extrai o preço promocional/vigente no card do Mercado Livre, ignorando
        preços riscados/anteriores e parcelas, e priorizando o menor valor válido.
        """
        try:
            candidates = card.evaluate(
                """(cardEl) => {
                    const clone = cardEl.cloneNode(true);
                    clone.querySelectorAll(
                        's, del, [class*="previous"], [class*="original"], [class*="strike"], [class*="installments"]'
                    ).forEach(el => el.remove());

                    const values = [];
                    const moneyEls = clone.querySelectorAll('.andes-money-amount');

                    for (const moneyEl of moneyEls) {
                        const fracEl = moneyEl.querySelector('.andes-money-amount__fraction');
                        const centsEl = moneyEl.querySelector('.andes-money-amount__cents');
                        if (fracEl) {
                            const frac = (fracEl.textContent || '').trim().replace(/[^\\d.]/g, '');
                            const cents = centsEl ? (centsEl.textContent || '').trim().replace(/[^\\d]/g, '') : '';
                            if (frac) {
                                values.push(cents ? `${frac},${cents.slice(0, 2)}` : frac);
                            }
                        } else {
                            const txt = (moneyEl.innerText || '').trim();
                            if (txt) values.push(txt);
                        }
                    }

                    if (values.length > 0) {
                        return values;
                    }

                    return [clone.innerText || ''];
                }"""
            )
        except Exception:
            candidates = [card.inner_text()]

        valid_prices: List[float] = []
        for raw_candidate in candidates or []:
            parsed = self._parse_brl_price(raw_candidate)
            if parsed is not None and parsed not in valid_prices:
                valid_prices.append(parsed)

        if not valid_prices:
            return None

        return min(valid_prices)

    def _scrape_via_public_api(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        """Tenta coletar via API pública do Mercado Livre para evitar bloqueio de login no front-end."""
        products: List[ScrapedProduct] = []
        seen_ids = set()
        seen_urls = set()
        seen_title_prices = set()
        max_items = limit if (limit and limit > 0) else 50
        offset = 0
        page_size = min(50, max_items)

        headers = {
            "accept": "application/json, text/plain, */*",
            "accept-language": "pt-BR,pt;q=0.9",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        }

        while len(products) < max_items:
            encoded_q = urllib.parse.quote(query.strip())
            api_url = f"https://api.mercadolibre.com/sites/MLB/search?q={encoded_q}&offset={offset}&limit={page_size}"

            resp = cffi_requests.get(api_url, headers=headers, impersonate="chrome124", timeout=15)
            if resp.status_code != 200:
                print(f"[ML API] Status {resp.status_code} ao consultar API pública. Acionando fallback Chrome...")
                return []

            data = resp.json()
            results = data.get("results", [])
            if not results:
                break

            for item in results:
                if len(products) >= max_items:
                    break

                ext_id = str(item.get("id", "")).strip()
                title = (item.get("title") or "").strip()
                raw_price = item.get("price")
                if not title or raw_price is None:
                    continue

                price = float(raw_price)
                if not (20.0 <= price <= 35000.0):
                    continue

                product_url = (item.get("permalink") or "").strip()
                if not product_url:
                    continue

                norm_url = self._normalize_url(product_url)
                title_price_key = self._normalize_title_key(title, price)

                if (ext_id and ext_id in seen_ids) or (norm_url and norm_url in seen_urls) or (title_price_key in seen_title_prices):
                    continue

                image_url = item.get("thumbnail") or ""
                if image_url.startswith("http://"):
                    image_url = image_url.replace("http://", "https://", 1)
                if "-I.jpg" in image_url:
                    image_url = image_url.replace("-I.jpg", "-O.jpg")

                condition_raw = (item.get("condition") or "").lower()
                condition = ConditionEnum.USED if condition_raw == "used" else ConditionEnum.NEW

                if ext_id:
                    seen_ids.add(ext_id)
                if norm_url:
                    seen_urls.add(norm_url)
                seen_title_prices.add(title_price_key)

                products.append(
                    ScrapedProduct(
                        external_id=ext_id or f"ml_api_{len(products) + 1}",
                        title=title,
                        price=price,
                        currency=item.get("currency_id") or "BRL",
                        platform=self.platform_name,
                        condition=condition,
                        category=category,
                        location="Brasil",
                        product_url=product_url,
                        image_url=image_url,
                    )
                )

            paging = data.get("paging", {})
            total_available = paging.get("total", 0)
            offset += len(results)
            if offset >= total_available or len(results) == 0:
                break

        if products:
            print(f"[ML API] Sucesso! {len(products)} produtos coletados diretamente via API.")
        return products

    def _scrape_sync(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        try:
            api_products = self._scrape_via_public_api(query, category, limit)
            if api_products:
                return api_products
        except Exception as api_err:
            print(f"[ML API] Falha ({api_err}), seguindo para Playwright...")

        products: List[ScrapedProduct] = []
        seen_ids = set()
        seen_urls = set()
        seen_title_prices = set()
        max_items = limit if (limit and limit > 0) else float("inf")

        clean_query = query.strip()
        encoded_query = urllib.parse.quote(clean_query)
        search_url = f"https://lista.mercadolivre.com.br/{encoded_query}"

        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe"),
        ]

        chrome_executable = next((path for path in chrome_paths if os.path.exists(path)), None)
        headless_mode = os.getenv("ML_HEADLESS", "true").lower() != "false"

        with sync_playwright() as p:
            user_data_dir = "./playwright_chrome_profile"

            launch_kwargs = {
                "headless": headless_mode,
                "args": [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                ],
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "viewport": {"width": 1280, "height": 800},
            }

            if chrome_executable:
                launch_kwargs["executable_path"] = chrome_executable

            context = p.chromium.launch_persistent_context(user_data_dir, **launch_kwargs)
            page = context.new_page()

            try:
                print(f"[ML Chrome Scraper] Iniciando busca paginada: {search_url}")
                page.goto(search_url, timeout=60000, wait_until="domcontentloaded")

                page_number = 1

                while len(products) < max_items:
                    print(f"[ML Chrome Scraper] --- Coletando Página {page_number} ---")

                    current_url = page.url
                    if "account-verification" in current_url or "login" in current_url:
                        print("\n" + "!" * 80)
                        print("[ATENÇÃO ML] O Mercado Livre solicitou verificação de conta.")
                        print("Defina ML_HEADLESS=false no .env uma vez para autenticar e salvar a sessão.")
                        print("Aguardando até 3 minutos para autenticação...")
                        print("!" * 80 + "\n")

                        auth_deadline = time.time() + 180
                        while time.time() < auth_deadline:
                            if "account-verification" not in page.url and "login" not in page.url:
                                print("[ML Chrome Scraper] Autenticação concluída! Retomando coleta...")
                                break
                            time.sleep(2)

                    cards = []
                    start_time = time.time()
                    selector_query = "li.ui-search-layout__item, div.poly-card"

                    while time.time() - start_time < 20:
                        cards = page.locator(selector_query).all()
                        if len(cards) > 0:
                            break
                        page.evaluate("window.scrollTo(0, 400);")
                        time.sleep(1.5)

                    if not cards:
                        print(f"[ML Chrome Scraper] Nenhum card encontrado na página {page_number}. Fim da paginação.")
                        break

                    items_added_this_page = 0

                    for idx, card in enumerate(cards):
                        if len(products) >= max_items:
                            break

                        try:
                            title_elem = card.locator("a.poly-component__title, h2, h3, a.ui-search-item__title").first
                            if title_elem.count() == 0:
                                continue
                            title = title_elem.inner_text().strip()
                            if not title or len(title) < 3:
                                continue

                            link_elem = card.locator("a").first
                            if link_elem.count() == 0:
                                continue
                            product_url = (link_elem.get_attribute("href") or "").strip()
                            if not product_url:
                                continue

                            price = self._extract_current_price(card)
                            if price is None:
                                continue

                            ext_id = ""
                            if "MLB-" in product_url:
                                try:
                                    parts = product_url.split("MLB-")[1].split("?")[0].split("/")[0]
                                    ext_id = f"MLB{parts}"
                                except Exception:
                                    pass
                            elif "/p/MLB" in product_url:
                                try:
                                    parts = product_url.split("/p/MLB")[1].split("?")[0].split("/")[0]
                                    ext_id = f"MLB{parts}"
                                except Exception:
                                    pass

                            norm_url = self._normalize_url(product_url)
                            title_price_key = self._normalize_title_key(title, price)

                            if (
                                (ext_id and ext_id in seen_ids)
                                or (norm_url and norm_url in seen_urls)
                                or (title_price_key in seen_title_prices)
                            ):
                                continue

                            if not ext_id:
                                ext_id = f"ml_p{page_number}_i{idx}"

                            if ext_id:
                                seen_ids.add(ext_id)
                            if norm_url:
                                seen_urls.add(norm_url)
                            seen_title_prices.add(title_price_key)

                            img_elem = card.locator("img").first
                            image_url = ""
                            if img_elem.count() > 0:
                                image_url = (
                                    img_elem.get_attribute("data-src")
                                    or img_elem.get_attribute("data-lazy-src")
                                    or img_elem.get_attribute("data-original")
                                    or img_elem.get_attribute("src")
                                    or ""
                                )
                                if image_url.startswith("//"):
                                    image_url = "https:" + image_url
                                elif image_url.startswith("/"):
                                    image_url = f"https://www.mercadolivre.com.br{image_url}"

                                if "-I.jpg" in image_url:
                                    image_url = image_url.replace("-I.jpg", "-O.jpg")

                            products.append(
                                ScrapedProduct(
                                    external_id=ext_id,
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
                            items_added_this_page += 1
                        except Exception:
                            continue

                    print(
                        f"[ML Chrome Scraper] Página {page_number}: {items_added_this_page} novos produtos adicionados "
                        f"(Total acumulado: {len(products)})"
                    )

                    if len(products) >= max_items:
                        break

                    next_button = page.locator(
                        "a.andes-pagination__link[title='Seguinte'], li.andes-pagination__button--next a"
                    ).first

                    if next_button.count() > 0 and next_button.is_visible():
                        print(f"[ML Chrome Scraper] Navegando para a página {page_number + 1}...")
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
                        time.sleep(1)

                        next_button.click()
                        page_number += 1
                        time.sleep(3)
                    else:
                        print("[ML Chrome Scraper] Fim da paginação.")
                        break

            except Exception as e:
                print(f"[ML Chrome Scraper Exception]: {e}")
            finally:
                context.close()

            print(f"[ML Chrome Scraper] Finalizado! Total coletado: {len(products)} produtos em {page_number} página(s).")
            return products

    async def scrape(self, query: str, category: CategoryEnum, limit: Optional[int] = None) -> List[ScrapedProduct]:
        cb = self.circuit_breaker

        @with_resilience(timeout=300.0, max_retries=2, backoff_factor=1.0, circuit_breaker=cb)
        async def _execution():
            res = await asyncio.to_thread(self._scrape_sync, query, category, limit)
            cb.record_success()
            return res

        try:
            return await _execution()
        except Exception as e:
            print(f"[Mercado Livre Resiliência] Erro: {e}")
            return []