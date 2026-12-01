from typing import Literal
from sema.runtime.base import SemaType
from sema.runtime.property_format import MonthDay


class TouSeason(SemaType):
    """Sema: https://schemas.electricity.works/types/tou.season/000"""

    name: str
    start: MonthDay
    end: MonthDay
    type_name: Literal["tou.season"] = "tou.season"
    version: Literal["000"] = "000"
