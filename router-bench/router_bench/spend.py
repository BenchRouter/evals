"""Hard spend guard: reserve worst-case cost before each call, settle with reported cost_usd, abort at the cap."""
from __future__ import annotations

import threading

DEFAULT_CAP_USD = 75.0


class BudgetExceeded(RuntimeError):
    pass


class SpendGuard:
    def __init__(self, cap_usd: float = DEFAULT_CAP_USD, spent_usd: float = 0.0) -> None:
        self.cap = float(cap_usd)
        self.spent = float(spent_usd)  # settled cost_usd (resume adds prior spend)
        self.reserved = 0.0
        self.aborted = False
        self._lock = threading.Lock()

    def reserve(self, worst_case_usd: float) -> float:
        with self._lock:
            if self.aborted or self.spent + self.reserved + worst_case_usd > self.cap:
                self.aborted = True
                raise BudgetExceeded(f"spend guard: settled ${self.spent:.4f} + in-flight ${self.reserved:.4f} + "
                                     f"next worst case ${worst_case_usd:.4f} > cap ${self.cap:.2f}")
            self.reserved += worst_case_usd
            return worst_case_usd

    def settle(self, reserved: float, actual_usd: float | None) -> None:
        with self._lock:
            self.reserved -= reserved
            # Unknown cost counts as the full reservation (conservative).
            self.spent += reserved if actual_usd is None else float(actual_usd)
            if self.spent >= self.cap:
                self.aborted = True

    def snapshot(self) -> dict[str, float | bool]:
        with self._lock:
            return {"cap_usd": self.cap, "spent_usd": round(self.spent, 6), "reserved_usd": round(self.reserved, 6), "aborted": self.aborted}


def worst_case_call_usd(prompt_tokens_est: int, max_tokens: int, max_price_per_m: dict[str, float], fee_usd: float = 0.0) -> float:
    """Upper bound for one call given provider.max_price caps (USD per million tokens), with 25% prompt-size headroom."""
    return (prompt_tokens_est * 1.25 * max_price_per_m["prompt"] + max_tokens * max_price_per_m["completion"]) / 1e6 + fee_usd
