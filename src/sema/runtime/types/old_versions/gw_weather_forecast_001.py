from typing import Literal
from pydantic import model_validator
from sema.runtime.base import SemaType
from sema.runtime.property_format import LeftRightDot
from sema.runtime.property_format import UTCMilliseconds
from sema.runtime.property_format import UtcIso8601Seconds
from sema.runtime.types.gw_weather_forecast_series import GwWeatherForecastSeries
from sema.runtime.types.old_versions.gw_weather_forecast_002 import GwWeatherForecast002


class GwWeatherForecast001(SemaType):
    """Sema: https://schemas.electricity.works/types/gw.weather.forecast/001"""

    bundle_name: LeftRightDot
    message_created_ms: UTCMilliseconds
    first_slice_start: UtcIso8601Seconds
    series_list: list[GwWeatherForecastSeries]
    type_name: Literal["gw.weather.forecast"] = "gw.weather.forecast"
    version: Literal["001"] = "001"

    @model_validator(mode="after")
    def check_axiom_1(self) -> "GwWeatherForecast001":
        """
        Axiom 1: NonEmptySeriesList
        SeriesList SHALL be non-empty.
        """
        if len(self.series_list) == 0:
            raise ValueError(
                "Axiom 1 (NonEmptySeriesList) failed: SeriesList must be non-empty."
            )
        return self

    @model_validator(mode="after")
    def check_axiom_2(self) -> "GwWeatherForecast001":
        """
        Axiom 2: EqualValueLengths
        Every series in SeriesList SHALL have the same len(Values).
        """
        lengths = {s.channel_name: len(s.values) for s in self.series_list}
        if len(set(lengths.values())) > 1:
            raise ValueError(
                "Axiom 2 (EqualValueLengths) failed: every series must have the "
                f"same len(Values); got {lengths!r}."
            )
        return self

    @model_validator(mode="after")
    def check_axiom_3(self) -> "GwWeatherForecast001":
        """
        Axiom 3: DistinctChannels
        ChannelName SHALL be distinct across SeriesList.
        """
        names = [s.channel_name for s in self.series_list]
        if len(set(names)) != len(names):
            raise ValueError(
                "Axiom 3 (DistinctChannels) failed: ChannelName must be distinct "
                f"across SeriesList; got {names!r}."
            )
        return self

    @model_validator(mode="after")
    def check_axiom_4(self) -> "GwWeatherForecast001":
        """
        Axiom 4: DistinctQuantities
        Quantity SHALL be distinct across SeriesList.
        """
        quantities = [s.quantity for s in self.series_list]
        if len(set(quantities)) != len(quantities):
            raise ValueError(
                "Axiom 4 (DistinctQuantities) failed: Quantity must be distinct "
                f"across SeriesList; got {[q.value for q in quantities]!r}."
            )
        return self

    def upgrade(self) -> GwWeatherForecast002:
        """
        - ForecastUid: add (uuid4.str, required), the forecast's identity minted by the service before the send
        """
        raise SemaType.upgrade_requires_context(
            "GwWeatherForecast001 cannot be upgraded to "
            "GwWeatherForecast002 without context: v002 requires "
            "ForecastUid, which only the emitting service mints; it SHALL NOT be "
            "fabricated."
        )
