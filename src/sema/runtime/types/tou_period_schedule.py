from typing import Literal
from sema.runtime.base import SemaType
from sema.runtime.enums import TouPeriod
from sema.runtime.types.gw_tou_window import GwTouWindow


class TouPeriodSchedule(SemaType):
    """Sema: https://schemas.electricity.works/types/tou.period.schedule/000"""

    period: TouPeriod
    utility_label: str
    windows: list[GwTouWindow]
    type_name: Literal["tou.period.schedule"] = "tou.period.schedule"
    version: Literal["000"] = "000"
