from typing import Literal
from sema.runtime.base import SemaType
from sema.runtime.enums import PicoResetCause
from sema.runtime.property_format import NonNegativeInt
from sema.runtime.types.pico_heartbeat import PicoHeartbeat


class PicoHeartbeat000(SemaType):
    """Sema: https://schemas.electricity.works/types/pico.heartbeat/000"""

    hw_uid: str
    uptime_s: NonNegativeInt
    reset_cause: PicoResetCause
    type_name: Literal["pico.heartbeat"] = "pico.heartbeat"
    version: Literal["000"] = "000"

    def upgrade(self) -> "PicoHeartbeat":
        """
        - RssiDbm: add, optional (the WiFi link's signal strength; absent on a wired link)
        """
        data = self.model_dump()
        data["version"] = "001"
        return PicoHeartbeat.model_validate(data)
