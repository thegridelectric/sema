from typing import Literal
from sema.runtime.base import SemaType
from sema.runtime.enums import I2cAdcChannel
from sema.runtime.property_format import PositiveFloat
from sema.runtime.property_format import SpaceheatName


class I2cCtChannelConfig(SemaType):
    """Sema: https://schemas.electricity.works/types/i2c.ct.channel.config/000"""

    channel_name: SpaceheatName
    adc_channel: I2cAdcChannel
    volts_per_amp: PositiveFloat
    type_name: Literal["i2c.ct.channel.config"] = "i2c.ct.channel.config"
    version: Literal["000"] = "000"
