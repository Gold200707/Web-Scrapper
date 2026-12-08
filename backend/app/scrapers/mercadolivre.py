import urllib.parse
import asyncio
import os
import time
import re
from typing import List, Optional
from playwright.sync_api import sync_playwright

from app.schemas.product import ScrapedProduct, CategoryEnum, ConditionEnum
from app.scrapers.base import BaseScraper
from app.core.resilience import with_resilience


class MercadoLivreScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="Mercado Livre")

    def _scrape_sync(self, query: str, category: CategoryEnum, limit: Optional[int]) -> List[ScrapedProduct]:
        products: List[ScrapedProduct] = []
        seen_ids = set()
        # Sem limite definido, varre todas as páginas disponíveis na busca
        max_items = limit if (limit and limit > 0) else float("inf")
        
        clean_query = query.strip()
        encoded_query = urllib.parse.quote(clean_query)
        search_url = f"https://lista.mercadolivre.com.br/{encoded_query}"

        # Caminhos padrão do Google Chrome no Windows
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe")
        ]
        
        chrome_executable = next((path for path in chrome_paths if os.path.exists(path)), None)

        with sync_playwright() as p:
            user_data_dir = "./playwright_chrome_profile"
            
            launch_kwargs = {
                "headless": True, # Defina como False caso queira assistir o navegador em ação
                "args": [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-setuid-sandbox"
                ],
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "viewport": {"width": 1280, "height": 800}
            }

            if chrome_executable:
                launch_kwargs["executable_path"] = chrome_executable

            context = p.chromium.launch_persistent_context(user_data_dir, **launch_kwargs)
            page = context.new_page()

            try:
                print(f"[ML Chrome Scraper] Iniciando busca paginada sem limite: {search_url}")
                page.goto(search_url, timeout=60000, wait_until="domcontentloaded")
                
                page_number = 1

                while len(products) < max_items:
                    print(f"[ML Chrome Scraper] --- Coletando Página {page_number} ---")

                    # Checagem de redirecionamento para login/verificação
                    current_url = page.url
                    if "account-verification" in current_url or "login" in current_url:
                        print("\n" + "!" * 80)
                        print("[ATENÇÃO ML] O Mercado Livre solicitou verificação de conta.")
                        print("Aguardando até 3 minutos para autenticação...")
                        print("!" * 80 + "\n")

                    # Polling dinâmico para garantir que os produtos carregaram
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

                    print(f"[ML Chrome Scraper] Cards encontrados no DOM da página {page_number}: {len(cards)}")

                    items_added_this_page = 0

                    for card in cards:
                        if len(products) >= max_items:
                            break
                        
                        try:
                            # Título
                            title_elem = card.locator("a.poly-component__title, h2, h3, a.ui-search-item__title").first
                            if title_elem.count() == 0:
                                continue
                            title = title_elem.inner_text().strip()
                            if not title or len(title) < 3:
                                continue

                            # URL e ID
                            link_elem = card.locator("a").first
                            if link_elem.count() == 0:
                                continue
                            product_url = link_elem.get_attribute("href") or ""
                            if not product_url:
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
                            
                            if not ext_id:
                                ext_id = f"ml_{len(products)+1}"

                            if ext_id in seen_ids:
                                continue

                            # --- CORREÇÃO DE PREÇO BLINDADA ---
                            price_container = card.locator("div.poly-price__current, div.ui-search-price, div.andes-money-amount").first
                            price_text = price_container.inner_text() if price_container.count() > 0 else card.inner_text()

                            price_match = re.search(r'(?:R\$\s*)?([\d\.]+,\d{2})', price_text)
                            if not price_match:
                                price_match = re.search(r'R\$\s*([\d\.,]+)', price_text)

                            if not price_match:
                                continue

                            raw_p = price_match.group(1)
                            clean_str = raw_p.replace('.', '').replace(',', '.')

                            try:
                                price = float(clean_str)
                            except ValueError:
                                continue

                            # Filtro de segurança contra valores irrealistas
                            if price < 20.0:
                                continue

                            seen_ids.add(ext_id)

                            # --- CORREÇÃO DE IMAGEM ROBUSTA ---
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
                                    platform=self.platform_name,
                                    condition=ConditionEnum.NEW,
                                    category=category,
                                    location="Brasil",
                                    product_url=product_url,
                                    image_url=image_url
                                )
                            )
                            items_added_this_page += 1
                        except Exception:
                            continue

                    print(f"[ML Chrome Scraper] Página {page_number}: {items_added_this_page} novos produtos adicionados (Total acumulado: {len(products)})")

                    if len(products) >= max_items:
                        break

                    # Lógica de Paginação (Botão 'Seguinte')
                    next_button = page.locator("a.andes-pagination__link[title='Seguinte'], li.andes-pagination__button--next a").first

                    if next_button.count() > 0:
                        if next_button.is_visible():
                            print(f"[ML Chrome Scraper] Navegando para a página {page_number + 1}...")
                            page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
                            time.sleep(1)
                            
                            next_button.click()
                            page_number += 1
                            time.sleep(3)
                        else:
                            print("[ML Chrome Scraper] Botão 'Seguinte' não visível. Fim da paginação.")
                            break
                    else:
                        print("[ML Chrome Scraper] Botão de próxima página não encontrado. Fim da paginação.")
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