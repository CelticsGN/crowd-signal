import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, PropertyMock, patch

import pandas as pd

from engine.data.aggregator import MarketDataAggregator


class MarketContextTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ticker = Mock()
        self.ticker.history.return_value = pd.DataFrame(
            {
                "Open": [100, 101],
                "High": [102, 104],
                "Low": [99, 100],
                "Close": [100, 103],
                "Volume": [1000, 2000],
            },
            index=pd.date_range("2026-12-22 09:15", periods=2, freq="min", tz="Asia/Kolkata"),
        )
        self.aggregator = MarketDataAggregator()

    async def fetch_context(self):
        with (
            patch("engine.data.yfinance_connector.yf.Ticker", return_value=self.ticker),
            patch.object(self.aggregator._news, "fetch", new_callable=AsyncMock, return_value=[]),
        ):
            return await self.aggregator.fetch_context("INFY.NS")

    async def test_keeps_stock_data_when_options_have_no_expiry(self):
        self.ticker.options = ()
        context = await self.fetch_context()
        self.assertEqual(context.current_price, 103)
        self.assertEqual(context.price_change_pct, 3)
        self.assertIsNotNone(context.volume_vs_avg)
        self.assertIsNone(context.options_put_call_ratio)
        self.ticker.option_chain.assert_not_called()

    async def test_keeps_stock_data_when_options_requests_fail(self):
        with patch.object(
            type(self.ticker), "options", new_callable=PropertyMock,
            side_effect=RuntimeError("429 Too Many Requests"), create=True,
        ):
            context = await self.fetch_context()
        self.assertEqual(context.current_price, 103)
        self.assertIsNone(context.options_put_call_ratio)

        self.ticker.options = ("2026-12-24",)
        self.ticker.option_chain.side_effect = RuntimeError("provider unavailable")
        context = await self.fetch_context()
        self.assertEqual(context.current_price, 103)
        self.assertIsNone(context.options_put_call_ratio)

    async def test_uses_options_ratio_when_available(self):
        self.ticker.options = ("2026-12-24",)
        self.ticker.option_chain.return_value = SimpleNamespace(
            calls=pd.DataFrame({"openInterest": [100]}),
            puts=pd.DataFrame({"openInterest": [175]}),
        )
        context = await self.fetch_context()
        self.assertEqual(context.current_price, 103)
        self.assertEqual(context.options_put_call_ratio, 1.75)
