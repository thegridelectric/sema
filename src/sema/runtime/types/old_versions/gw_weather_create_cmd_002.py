from typing import Literal
from sema.runtime.base import SemaType
from sema.runtime.types.gw_weather_channel_gt import GwWeatherChannelGt
from sema.runtime.types.gw_weather_create_cmd import GwWeatherCreateCmd
from sema.runtime.types.gw_weather_forecast_bundle_gt import GwWeatherForecastBundleGt
from sema.runtime.types.gw_weather_forecast_channel_gt import GwWeatherForecastChannelGt
from sema.runtime.types.gw_weather_location_gt import GwWeatherLocationGt
from sema.runtime.types.gw_weather_seasonal_template_gt import (
    GwWeatherSeasonalTemplateGt,
)
from sema.runtime.types.old_versions.gw_weather_station_gt_000 import (
    GwWeatherStationGt000,
)


class GwWeatherCreateCmd002(SemaType):
    """Sema: https://schemas.electricity.works/types/gw.weather.create.cmd/002"""

    record: (
        GwWeatherChannelGt
        | GwWeatherForecastBundleGt
        | GwWeatherForecastChannelGt
        | GwWeatherLocationGt
        | GwWeatherSeasonalTemplateGt
        | GwWeatherStationGt000
    )
    proof: str | None = None
    type_name: Literal["gw.weather.create.cmd"] = "gw.weather.create.cmd"
    version: Literal["002"] = "002"

    def upgrade(self) -> GwWeatherCreateCmd:
        """
        - Record: gw.weather.station.gt 000 -> 001
        """
        data = self.model_dump()
        if isinstance(self.record, GwWeatherStationGt000):
            data["record"] = self.record.upgrade()
        data["version"] = "003"
        return GwWeatherCreateCmd.model_validate(data)
