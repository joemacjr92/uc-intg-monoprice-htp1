"""
Monoprice HTP-1 driver for Unfolded Circle Remote.

:copyright: (c) 2026 by Meir Miyara.
:license: MPL-2.0, see LICENSE for more details.
"""

import logging

from ucapi_framework import BaseIntegrationDriver
from intg_monoprice_htp1.config import HTP1Config
from intg_monoprice_htp1.device import HTP1Device
from intg_monoprice_htp1.media_player import HTP1MediaPlayer
from intg_monoprice_htp1.remote import HTP1Remote
from intg_monoprice_htp1.sensor import create_sensors
from intg_monoprice_htp1.selector import create_selects
from intg_monoprice_htp1.number import create_numbers

_LOG = logging.getLogger(__name__)


def _install_command_boundary_diagnostics(api) -> None:
    """Temporarily instrument ucapi's incoming entity-command boundary.

    The command router lives in the pinned ucapi dependency, outside this
    integration. Wrap its instance method so we can observe the message before
    entity resolution and dispatch without changing framework behavior.
    """
    if getattr(api, "_htp1_command_boundary_diagnostics_installed", False):
        return

    original_handler = api._entity_command

    async def diagnostic_entity_command(websocket, req_id, msg_data):
        remote_address = getattr(websocket, "remote_address", None)
        entity_id = msg_data.get("entity_id") if isinstance(msg_data, dict) else None
        cmd_id = msg_data.get("cmd_id") if isinstance(msg_data, dict) else None
        incoming_entity_type = msg_data.get("entity_type") if isinstance(msg_data, dict) else None
        params = msg_data.get("params") if isinstance(msg_data, dict) else None

        _LOG.info(
            "[UC COMMAND BOUNDARY] received: req_id=%s remote=%s entity_id=%r "
            "entity_type=%r cmd_id=%r params=%r",
            req_id,
            remote_address,
            entity_id,
            incoming_entity_type,
            cmd_id,
            params,
        )

        entity = api.configured_entities.get(entity_id) if entity_id else None
        if entity is None:
            _LOG.warning(
                "[UC COMMAND BOUNDARY] entity resolution failed: "
                "req_id=%s entity_id=%r cmd_id=%r",
                req_id,
                entity_id,
                cmd_id,
            )
        else:
            _LOG.info(
                "[UC COMMAND BOUNDARY] entity resolved: req_id=%s "
                "entity_id=%r resolved_type=%r entity=%s",
                req_id,
                entity_id,
                getattr(entity, "entity_type", None),
                getattr(entity, "name", None) or getattr(entity, "id", None),
            )
            _LOG.info(
                "[UC COMMAND BOUNDARY] dispatching to framework entity handler: "
                "req_id=%s entity_id=%r cmd_id=%r",
                req_id,
                entity_id,
                cmd_id,
            )

        try:
            await original_handler(websocket, req_id, msg_data)
        except Exception:
            _LOG.exception(
                "[UC COMMAND BOUNDARY] framework command processing raised: "
                "req_id=%s entity_id=%r cmd_id=%r",
                req_id,
                entity_id,
                cmd_id,
            )
            raise

        _LOG.info(
            "[UC COMMAND BOUNDARY] framework command processing returned: "
            "req_id=%s entity_id=%r cmd_id=%r",
            req_id,
            entity_id,
            cmd_id,
        )

    # This is an instance-level wrapper: only this integration's API instance
    # is instrumented, and the original ucapi handler remains responsible for
    # validation, lookup, dispatch, and acknowledgement.
    api._entity_command = diagnostic_entity_command
    api._htp1_command_boundary_diagnostics_installed = True


class HTP1Driver(BaseIntegrationDriver[HTP1Device, HTP1Config]):
    """Monoprice HTP-1 integration driver."""

    def __init__(self):
        super().__init__(
            device_class=HTP1Device,
            entity_classes=[
                HTP1MediaPlayer,
                HTP1Remote,
                lambda cfg, dev: create_sensors(cfg, dev),
                lambda cfg, dev: create_selects(cfg, dev),
                lambda cfg, dev: create_numbers(cfg, dev),
            ],
            driver_id="monoprice_htp1",
            # Start the persistent HTP-1 WebSocket connection before registering entities.
            require_connection_before_registry=True,
        )
        _install_command_boundary_diagnostics(self.api)
