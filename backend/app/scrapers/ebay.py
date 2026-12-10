import asyncio
import base64
import os
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.resilience import with_resilience
from app.schemas.product import CategoryEnum, ConditionEnum, ScrapedProduct
from app.scrapers.base import BaseScraper


class EbayScraper(BaseScraper):
    def __init__(self):
        super().__init__(platform_name="eBay")
        self.client_id = os.getenv("EBAY_CLIENT_ID", "").strip()
        self.client_secret = os.getenv("EBAY_CLIENT_SECRET", "").strip()
        self.marketplace_id = os.getenv("EBAY_MARKETPLACE_ID", "EBAY_US").strip() or "EBAY_US"
        self.use_sandbox = os.getenv("EBAY_SANDBOX", "false").strip().lower() in ("1", "true", "yes")

        base_host = "https://api.sandbox.ebay.com" if self.use_sandbox else "https://api.ebay.com"
        self.token_url = f"{base_host}/identity/v1/oauth2/token"
        self.search_url = f"{base_host}/buy/browse/v1/item_summary/search"

        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0.0

    def _get_access_token_sync(self) -> str:
        now = time.time()
        if self._access_token and now < (self._token_expires_at - 60):
            return self._access_token

        if not self.client_id or not self.client_secret:
            raise RuntimeError("Credenciais EBAY_CLIENT_ID / EBAY_CLIENT_SECRET não configuradas no ambiente.")

        credentials = f"{self.client_id}:{self.client_secret}".encode("utf-8")
        basic_auth = base64.b64encode(credentials).decode("ascii")

        headers = {
            "Authorization": f"Basic {basic_auth}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        data = {
            "grant_type": "client_credentials",
            "scope": "https://api.ebay.com/oauth/api_scope",
        }

        with httpx.Client(timeout=20.0) as client:
            resp = client.post(self.token_url, headers=headers, data=data)
            resp.raise_for_status()
            payload = resp.json()

        token = payload.get("access_token")
        expires_in = int(payload.get("expires_in", 7200))
        if not token:
            raise RuntimeError(f"Resposta OAuth do eBay sem access_token: {payload}")

        self._access_token = token
        self._token_expires_at = now + expires_in
        return token

    def _parse_positive_float(self, raw_val: Any) -> Optional[float]:
        if raw_val is None or isinstance(raw_val, bool):
            return None
        try:
            val = float(raw_val)
        except (TypeError, ValueError):
            return None
        return val if val > 0 else None

    def _extract_effective_price(self, item: Dict[str, Any]) -> Tuple[Optional[float], str]:
        """
        Retorna (preco_efetivo, moeda), priorizando o preço promocional/vigente
        e evitando usar preço base/cheio como valor principal.
        """
        price_obj = item.get("price") or {}
        marketing_obj = item.get("marketingPrice") or {}
        original_price_obj = marketing_obj.get("originalPrice") or {}

        base_price = self._parse_positive_float(price_obj.get("value"))
        original_price = self._parse_positive_float(original_price_obj.get("value"))

        promo_price: Optional[float] = None
        promo_currency: Optional[str] = None

        for promo_field in ("price", "discountedPrice"):
            candidate = marketing_obj.get(promo_field)
            if isinstance(candidate, dict):
                val = self._parse_positive_float(candidate.get("value"))
                if val is not None:
                    promo_price = val
                    promo_currency = str(candidate.get("currency") or "").strip()
                    break

        # Se houver preço promocional explícito, prioriza ele; caso contrário, usa price
        effective_price = promo_price if promo_price is not None else base_price

        # Proteção: se o valor escolhido coincidir com originalPrice e existir base_price menor, usa base_price
        if (
            effective_price is not None
            and original_price is not None
            and effective_price == original_price
            and base_price is not None
            and base_price < original_price
        ):
            effective_price = base_price

        currency = (
            promo_currency
            or str(price_obj.get("currency") or "").strip()
            or str(original_price_obj.get("currency") or "").strip()
            or "USD"
        )

        return effective_price, currency

    def _map_condition(self, item: Dict[str, Any]) -> ConditionEnum:
        cond_id = str(item.get("conditionId") or "").strip()
        cond_text = str(item.get("condition") or "").lower()

        # 1000 = New; outros códigos/textos usados/refurbished caem em USED
        if cond_id == "1000" or cond_text in ("new", "brand new"):
            return ConditionEnum.NEW
        if any(term in cond_text for term in ("used", "refurbished", "pre-owned", "open box", "for parts")):
            return ConditionEnum.USED

        title_l = str(item.get("title") or "").lower()
        if any(term in title_l for term in ("used", "pre-owned", "refurbished")):
            return ConditionEnum.USED
        return ConditionEnum.NEW

    def _extract_image_url(self, item: Dict[str, Any]) -> str:
        image_obj = item.get("image")
        if isinstance(image_obj, dict) and image_obj.get("imageUrl"):
            return str(image_obj["imageUrl"])

        add_images = item.get("additionalImages")
        if isinstance(add_images, list):
            for img in add_images:
                if isinstance(img, dict) and img.get("imageUrl"):
                    return str(img["imageUrl"])

        return ""

    def _scrape_sync(
        self,
        query: str,
        category: CategoryEnum,
        limit: Optional[int],
    ) -> List[ScrapedProduct]:
        token = self._get_access_token_sync()

        max_items = limit if (limit and limit > 0) else 50
        batch_size = min(max_items, 50)
        offset = 0
        seen_ids = set()
        products: List[ScrapedProduct] = []

        headers = {
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": self.marketplace_id,
            "Accept": "application/json",
        }

        with httpx.Client(timeout=25.0) as client:
            while len(products) < max_items:
                current_limit = min(batch_size, max_items - len(products))
                params = {
                    "q": query,
                    "limit": str(current_limit),
                    "offset": str(offset),
                }

                print(f"[eBay Browse API] Buscando '{query}' (offset={offset}, limit={current_limit})...")
                resp = client.get(self.search_url, headers=headers, params=params)
                resp.raise_for_status()
                data = resp.json()

                summaries = data.get("itemSummaries") or []
                if not summaries:
                    print("[eBay Browse API] Nenhum item adicional retornado.")
                    break

                added_in_page = 0
                for item in summaries:
                    if len(products) >= max_items:
                        break

                    item_id = str(item.get("itemId") or "").strip()
                    title = str(item.get("title") or "").strip()
                    product_url = str(item.get("itemWebUrl") or "").strip()

                    if not item_id or item_id in seen_ids or not title or not product_url:
                        continue

                    price, currency = self._extract_effective_price(item)
                    if price is None or price <= 0:
                        continue

                    image_url = self._extract_image_url(item)
                    condition = self._map_condition(item)

                    seen_ids.add(item_id)
                    products.append(
                        ScrapedProduct(
                            external_id=item_id,
                            title=title,
                            price=price,
                            currency=currency,
                            product_url=product_url,
                            image_url=image_url,
                            platform=self.platform_name,
                            condition=condition,
                            category=category,
                        )
                    )
                    added_in_page += 1

                print(f"[eBay Browse API] Página (offset={offset}): +{added_in_page} itens (Total={len(products)})")

                if added_in_page == 0 or len(summaries) < current_limit:
                    break

                offset += len(summaries)
                # Teto prático de paginação da Browse API
                if offset >= 10000:
                    break

        print(f"[eBay Browse API] Coleta finalizada. Total: {len(products)} produtos.")
        return products

    async def scrape(
        self,
        query: str,
        category: CategoryEnum,
        limit: Optional[int] = None,
    ) -> List[ScrapedProduct]:
        cb = self.circuit_breaker

        @with_resilience(timeout=60.0, max_retries=2, backoff_factor=1.0, circuit_breaker=cb)
        async def _execution():
            res = await asyncio.to_thread(self._scrape_sync, query, category, limit)
            cb.record_success()
            return res

        try:
            return await _execution()
        except Exception as e:
            print(f"[eBay Browse API Resiliência] Falha: {e}")
            return []

    async def search(
        self,
        query: str,
        category: CategoryEnum = CategoryEnum.HARDWARE,
        limit: Optional[int] = None,
    ) -> List[ScrapedProduct]:
        return await self.scrape(query=query, category=category, limit=limit)