import asyncio
import functools
import logging
import time
from typing import Callable, Any, Type, List, Optional

logger = logging.getLogger("agregador_gamer.resilience")


class CircuitBreakerOpenException(Exception):
    """Exceção lançada quando o Circuit Breaker está ABERTO (interrompendo chamadas para a plataforma)."""
    pass


class CircuitBreaker:
    """Implementação simples do padrão Circuit Breaker."""
    
    def __init__(self, failure_threshold: int = 3, recovery_time: float = 60.0):
        self.failure_threshold = failure_threshold
        self.recovery_time = recovery_time
        self.failure_count = 0
        self.state = "CLOSED"  # CLOSED, OPEN, HALF-OPEN
        self.last_state_change = time.time()

    def record_failure(self):
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"
            self.last_state_change = time.time()
            logger.error(f"[CircuitBreaker] Estado alterado para ABERTO por {self.recovery_time}s após {self.failure_count} falhas.")

    def record_success(self):
        self.failure_count = 0
        if self.state != "CLOSED":
            logger.info("[CircuitBreaker] Serviço recuperado. Estado redefinido para FECHADO.")
            self.state = "CLOSED"

    def allow_execution(self) -> bool:
        if self.state == "OPEN":
            if time.time() - self.last_state_change > self.recovery_time:
                self.state = "HALF-OPEN"
                logger.info("[CircuitBreaker] Período de recuperação expirado. Estado alterado para HALF-OPEN (testando).")
                return True
            return False
        return True


def with_resilience(
    timeout: float = 12.0,
    max_retries: int = 2,
    backoff_factor: float = 1.0,
    circuit_breaker: Optional[CircuitBreaker] = None,
    exceptions_to_catch: List[Type[Exception]] = (Exception,)
):
    """
    Decorador para aplicar Timeout, Retries com Backoff e Circuit Breaker em métodos de Scraper.
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs) -> Any:
            cb = circuit_breaker

            if cb and not cb.allow_execution():
                logger.warning(f"[Resilience] Chamada para {func.__name__} bloqueada pelo Circuit Breaker (ABERTO).")
                raise CircuitBreakerOpenException(f"Serviço temporariamente indisponível pelo Circuit Breaker.")

            last_exception = None
            delay = backoff_factor

            for attempt in range(1, max_retries + 1):
                try:
                    logger.debug(f"[Resilience] Executando {func.__name__} (Tentativa {attempt}/{max_retries})")
                    
                    # Aplica timeout rígido na execução do scraper
                    return await asyncio.wait_for(func(*args, **kwargs), timeout=timeout)

                except asyncio.TimeoutError as te:
                    last_exception = te
                    logger.warning(f"[Timeout] {func.__name__} excedeu o limite de {timeout}s na tentativa {attempt}.")
                except exceptions_to_catch as e:
                    last_exception = e
                    logger.warning(f"[Erro] Falha em {func.__name__} na tentativa {attempt}: {str(e)}")

                if attempt < max_retries:
                    await asyncio.sleep(delay)
                    delay *= 2.0  # Exponential backoff

            # Se todas as tentativas falharem
            if cb:
                cb.record_failure()

            logger.error(f"[Resilience] {func.__name__} falhou definitivamente após {max_retries} tentativas.")
            raise last_exception

        return async_wrapper
    return decorator