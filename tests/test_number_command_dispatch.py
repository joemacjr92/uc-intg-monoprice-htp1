"""Exercise UC Number command dispatch through the framework entity API."""

from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from ucapi import StatusCodes
from ucapi.number import Commands

from intg_monoprice_htp1.number import HTP1Number


class TestHTP1NumberCommandDispatch(unittest.IsolatedAsyncioTestCase):
    """Verify UC's Entity.command() reaches the HTP-1 Number handler."""

    def setUp(self):
        self.device = SimpleNamespace(
            is_connected=True,
            log_id="number-test",
            adjust_number_value=AsyncMock(return_value=True),
            set_number_value=AsyncMock(return_value=True),
        )

        # Number subscription is unrelated to command dispatch; isolate this
        # test from the device's event-subscription implementation.
        self.subscription_patch = patch.object(
            HTP1Number, "subscribe_to_device"
        )
        self.subscription_patch.start()
        self.addCleanup(self.subscription_patch.stop)

        self.entity = HTP1Number(
            "number.test.center_channel_trim",
            "Center Channel Trim",
            self.device,
            "center_channel_trim",
            -12,
            12,
            0.25,
            2,
        )

    async def test_increment_dispatches_positive_adjustment(self):
        status = await self.entity.command(
            Commands.INCREMENT, None, websocket=None
        )

        self.assertEqual(status, StatusCodes.OK)
        self.device.adjust_number_value.assert_awaited_once_with(
            "center_channel_trim", 1, None
        )
        self.device.set_number_value.assert_not_awaited()

    async def test_decrement_dispatches_negative_adjustment_and_step(self):
        status = await self.entity.command(
            Commands.DECREMENT, {"step": 0.5}, websocket=None
        )

        self.assertEqual(status, StatusCodes.OK)
        self.device.adjust_number_value.assert_awaited_once_with(
            "center_channel_trim", -1, 0.5
        )
        self.device.set_number_value.assert_not_awaited()

    async def test_set_value_dispatches_absolute_value(self):
        status = await self.entity.command(
            Commands.SET_VALUE, {"value": 1.25}, websocket=None
        )

        self.assertEqual(status, StatusCodes.OK)
        self.device.set_number_value.assert_awaited_once_with(
            "center_channel_trim", 1.25
        )
        self.device.adjust_number_value.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
