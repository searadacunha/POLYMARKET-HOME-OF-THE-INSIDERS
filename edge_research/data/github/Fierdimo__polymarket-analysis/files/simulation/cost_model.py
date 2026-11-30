from __future__ import annotations

"""
Modelo de costos y payoff REAL de un mercado binario tipo Polymarket
("¿BTC sube en 5 min?").

Por qué existe: simulation/tracker.py modela el PnL como proporcional al
retorno del subyacente (instrumento lineal). Eso es FICTICIO para una opción
binaria. Aquí está el payoff correcto + la barrera de costos, que es el número
más decisivo del proyecto:

    ¿cuánto debe desviarse p_model del precio de mercado para ser +EV
    DESPUÉS de pagar el spread (y fees)?

Convención: trabajamos siempre con el lado que se compra ("YES" o "NO") a un
precio de share `a ∈ (0,1)`. Pagás `stake`, recibís `stake/a` shares; cada
share paga $1 si acierta, $0 si no.

    PnL_win  = stake*(1-a)/a
    PnL_lose = -stake
    EV(stake) = stake * (p_true - a) / a          [a = precio de ejecución]

⇒ Es +EV sii  p_true > a.  Como taker, a = mid + spread/2.  Por lo tanto la
barrera de edge sobre el mid es ≈ spread/2 (+ ajuste por fee). NO es min_edge=0.03
arbitrario: sale del libro real.

Los parámetros por defecto son CONSERVADORES y están marcados como pendientes
de calibración empírica con scripts/polymarket_cost_probe.py — no son verdad
revelada, son placeholders honestos.
"""

from dataclasses import dataclass


@dataclass
class PolymarketCostModel:
    # Spread bid-ask en unidades de probabilidad (0.02 = 2¢ sobre un contrato $1).
    # CALIBRAR con datos reales (scripts/polymarket_cost_probe.py). El spread de
    # los updown-5m es DINÁMICO: ~1¢ balanceado → ~19¢ visto en BTC a mitad de
    # ventana. 0.02 es solo un default; usar la distribución real medida.
    spread: float = 0.02
    # Fee REAL de Polymarket cripto (feeType="crypto_fees_v2", DECODIFICADO
    # 2026-05 de docs.polymarket.com/trading/fees + cross-check del pico):
    #     fee_usdc = C · fee_rate · p · (1 - p)            [C = nº de shares]
    # Verificado: pico en p=0.5, 100 sh = 100·0.07·0.25 = $1.75 (= doc oficial).
    # Crítico: SOLO el taker paga; el maker NUNCA (taker_only=True).
    # base_fee=1000 del API /fee-rate es el cap legacy en bps, NO se usa en v2.
    fee_rate: float = 0.07
    fee_exponent: float = 1.0   # cripto: exponente 1 → escala con p·(1-p)
    is_taker: bool = True       # maker ⇒ fee=0 Y captura el spread (no lo paga)
    # Slippage extra (prob. units) por cruzar más allá del best level con tamaño.
    slippage: float = 0.0

    # ------------------------------------------------------------------
    # Precio de ejecución
    # ------------------------------------------------------------------
    def fill_price_taker(self, mid: float) -> float:
        """Precio al que un TAKER compra un share (cruza el spread)."""
        return mid + self.spread / 2.0 + self.slippage

    # ------------------------------------------------------------------
    # Payoff binario correcto
    # ------------------------------------------------------------------
    def fee_frac_of_stake(self, a: float) -> float:
        """
        Fee como fracción del stake al ejecutar a precio `a`.
        fee_usdc = C·fee_rate·a^e·(1-a)^e ; stake = C·a ; e=1 (cripto) ⇒
            fee/stake = fee_rate·(1-a)         [taker]
            0                                  [maker — NUNCA paga fee]
        """
        if not self.is_taker:
            return 0.0
        a = min(max(a, 1e-6), 1.0 - 1e-6)
        return self.fee_rate * (a ** self.fee_exponent) * \
            ((1.0 - a) ** self.fee_exponent) / a

    def realized_pnl(self, won: bool, stake: float, fill_price: float) -> float:
        """PnL real de una apuesta binaria ya resuelta (payoff + fee real)."""
        a = min(max(fill_price, 1e-6), 1.0 - 1e-6)
        gross = stake * (1.0 - a) / a if won else -stake
        return gross - self.fee_frac_of_stake(a) * stake

    def expected_value(self, p_true: float, mid: float, side: str) -> float:
        """EV por $1 de stake comprando `side` (taker cruza spread; maker no)."""
        if side == "YES":
            p_win = p_true
            a = self.fill_price_taker(mid) if self.is_taker else mid
        else:
            p_win = 1.0 - p_true
            a = self.fill_price_taker(1.0 - mid) if self.is_taker else 1.0 - mid
        a = min(max(a, 1e-6), 1.0 - 1e-6)
        ev = (p_win - a) / a               # = p_win*(1-a)/a - (1-p_win)
        return ev - self.fee_frac_of_stake(a)

    # ------------------------------------------------------------------
    # La barrera: cuánto edge se necesita para ganar
    # ------------------------------------------------------------------
    def breakeven_prob(self, mid: float, side: str) -> float:
        """
        p_true mínimo (YES) / máximo (NO) para EV ≥ 0.
        EV/stake = (p_win - a)/a - fee_rate(1-a) = 0  ⇒  p_win = a + a·fee_rate·(1-a)
        """
        if side == "YES":
            a = self.fill_price_taker(mid) if self.is_taker else mid
            ff = self.fee_frac_of_stake(a)
            return a + a * ff
        else:
            a = self.fill_price_taker(1.0 - mid) if self.is_taker else 1.0 - mid
            ff = self.fee_frac_of_stake(a)
            return 1.0 - (a + a * ff)

    def breakeven_edge(self, mid: float = 0.5) -> float:
        """Edge mínimo |p_model − mid| para ser +EV. Barrera honesta vs la señal."""
        return self.breakeven_prob(mid, "YES") - mid

    def fee_per_100sh_at(self, p: float) -> float:
        """Fee USDC por 100 shares ejecutadas a precio p (para cross-check doc)."""
        if not self.is_taker:
            return 0.0
        return 100.0 * self.fee_rate * (p ** self.fee_exponent) * \
            ((1.0 - p) ** self.fee_exponent)


def _selfcheck() -> None:
    taker = PolymarketCostModel(spread=0.0)               # aislar la fee
    # Cross-check con doc oficial: pico de fee cripto = $1.75 / 100 sh @ p=0.5
    peak = taker.fee_per_100sh_at(0.5)
    assert abs(peak - 1.75) < 1e-9, peak
    # Sin spread y como MAKER: barrera 0 (no paga fee ni spread)
    maker = PolymarketCostModel(spread=0.10, is_taker=False)
    assert abs(maker.breakeven_edge(0.5)) < 1e-9, maker.breakeven_edge(0.5)
    # Taker sin spread: barrera de prob = a·fee_rate·(1-a) en a=0.5 = 0.0175
    # (= fee 3.5% del stake ⇒ 1.75 pts de prob; coincide con $1.75/100sh)
    assert abs(taker.breakeven_edge(0.5) - 0.0175) < 1e-6, taker.breakeven_edge(0.5)
    # Payoff binario correcto
    assert abs(PolymarketCostModel(spread=0, fee_rate=0).realized_pnl(True, 10, 0.5) - 10.0) < 1e-9

    print("[cost_model] selfcheck OK (pico fee cripto = $1.75/100sh @ p=0.5 ✓ doc)")

    print("\nBarrera de edge TAKER (|p_model − mid| mínimo para +EV), fee real 0.07:")
    print(f"  {'spread':>7} {'half-spread':>11} {'+ fee@0.5':>10} {'= barrera':>10}")
    for s in (0.00, 0.01, 0.02, 0.05, 0.10, 0.19):
        cm = PolymarketCostModel(spread=s)
        be = cm.breakeven_edge(0.5) * 100
        print(f"  {s*100:5.0f}¢ {s/2*100:9.2f}p {0.07*0.5*100:9.2f}p {be:9.2f}p")
    print("\nMAKER (taker_only ⇒ fee=0, y CAPTURA el spread en vez de pagarlo):")
    print(f"  barrera ≈ {PolymarketCostModel(spread=0.05, is_taker=False).breakeven_edge(0.5)*100:.2f} pts "
          f"(antes de adverse selection / fill risk)")
    print("\nVeredicto: como TAKER hay un piso de ~1.75 pts SOLO de fee (irreducible)")
    print("+ medio spread. Señal AUC≈0.534 ⇒ desviación « 1 pt → taker INVIABLE.")
    print("Única vía económica en estos mercados: MAKER (fee 0, captura spread).")
    print("Eso reencuadra la estrategia: el edge ya no es AUC direccional sino")
    print("fill ajustado por adverse selection. Ver árbol de pivotes (Bif. 2).")


if __name__ == "__main__":
    _selfcheck()
