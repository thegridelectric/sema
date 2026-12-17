from typing import Literal
from pydantic import StrictFloat, StrictInt, model_validator
from sema.runtime.base import SemaType
from sema.runtime.enums import PicoBoardVariant
from sema.runtime.property_format import FirmwareCommit
from sema.runtime.property_format import MacAddress
from sema.runtime.property_format import PositiveFloat
from sema.runtime.property_format import PositiveInt
from sema.runtime.property_format import SpaceheatName
from sema.runtime.types.async_btu_params import AsyncBtuParams


class AsyncBtuParams110(SemaType):
    """Sema: https://schemas.electricity.works/types/async.btu.params/110"""

    hw_uid: str
    actor_node_name: SpaceheatName
    flow_channel_name: SpaceheatName
    send_hz: bool
    read_ct_voltage: bool
    read_temps: bool
    hot_channel_name: SpaceheatName | None = None
    cold_channel_name: SpaceheatName | None = None
    ct_channel_name: SpaceheatName | None = None
    thermistor_beta: StrictInt | None = None
    capture_period_s: PositiveInt
    gallons_per_pulse: PositiveFloat
    async_capture_delta_gpm_x100: PositiveInt
    async_capture_delta_celsius_x100: PositiveInt | None = None
    async_capture_delta_ct_volts_x100: PositiveInt | None = None
    capture_offset_s: StrictFloat | None = None
    pico_board_variant: PicoBoardVariant
    micropython_version: str
    firmware_commit: FirmwareCommit
    mac_address: MacAddress
    type_name: Literal["async.btu.params"] = "async.btu.params"
    version: Literal["110"] = "110"

    @model_validator(mode="after")
    def check_axiom_1(self) -> "AsyncBtuParams110":
        """
        Axiom 1: ReadCtVoltageIffCtChannelName
        ReadCtVoltage is true iff CtChannelName is present.
        """
        truthy = [
            bool(self.read_ct_voltage),
            self.ct_channel_name is not None,
        ]
        if not (all(truthy) or not any(truthy)):
            raise ValueError(
                "Axiom 1: ReadCtVoltage and CtChannelName must either BOTH be "
                "set/present (True/nonnull) or BOTH be unset/absent."
            )
        return self

    @model_validator(mode="after")
    def check_axiom_2(self) -> "AsyncBtuParams110":
        """
        Axiom 2: ReadTempsIffTemperatureFields
        ReadTemps is true iff HotChannelName, ColdChannelName, ThermistorBeta
        and AsyncCaptureDeltaCelsiusX100 are all present; ReadTemps is false
        iff all four are absent.
        """
        present = [
            self.hot_channel_name is not None,
            self.cold_channel_name is not None,
            self.thermistor_beta is not None,
            self.async_capture_delta_celsius_x100 is not None,
        ]
        if self.read_temps and not all(present):
            raise ValueError(
                "Axiom 2: ReadTemps is true, so HotChannelName, ColdChannelName, "
                "ThermistorBeta and AsyncCaptureDeltaCelsiusX100 must all be present."
            )
        if not self.read_temps and any(present):
            raise ValueError(
                "Axiom 2: ReadTemps is false, so HotChannelName, ColdChannelName, "
                "ThermistorBeta and AsyncCaptureDeltaCelsiusX100 must all be absent."
            )
        return self

    def upgrade(self) -> "AsyncBtuParams":
        """
        - ReadCtVoltage, CtChannelName, AsyncCaptureDeltaCtVoltsX100: remove (120 reads the CT as RMS currents, not a peak voltage)
        - ReadCt: add
        - CtFundamentalChannelName, CtPlainChannelName, CtDeviceType, MainsHz, CtRatio, CtPrimaryTurns, CtBurdenOhms, CtGainX1000, AsyncCaptureDeltaCtMicroAmps: add, present iff ReadCt
        - ReadFlow: add, true (a 110 pico always has a flow meter)
        - FlowChannelName, SendHz, GallonsPerPulse, AsyncCaptureDeltaGpmX100: now optional, present iff ReadFlow
        """
        if self.read_ct_voltage:
            raise SemaType.upgrade_requires_context(
                "AsyncBtuParams110 cannot be upgraded to "
                "AsyncBtuParams while ReadCtVoltage is true: v120 "
                "reads the CT with its ratio, turns, burden, gain and mains frequency, "
                "which only the layout knows, and they SHALL NOT be fabricated."
            )
        data = self.model_dump()
        del data["read_ct_voltage"]
        data.pop("ct_channel_name", None)
        data.pop("async_capture_delta_ct_volts_x100", None)
        data["read_ct"] = False
        data["read_flow"] = True
        data["version"] = "120"
        return AsyncBtuParams.model_validate(data)
