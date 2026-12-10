from typing import Literal
from pydantic import StrictFloat, model_validator
from sema.runtime.base import SemaType
from sema.runtime.property_format import LeftRightDot
from sema.runtime.property_format import NonNegativeInt
from sema.runtime.property_format import UTCMilliseconds


class GwDeliveryCompleteness(SemaType):
    """Sema: https://schemas.electricity.works/types/gw.delivery.completeness/000"""

    source: LeftRightDot
    sink: LeftRightDot
    message_type_name: LeftRightDot
    window_start_unix_ms: UTCMilliseconds
    window_end_unix_ms: UTCMilliseconds
    published_count: NonNegativeInt
    delivered_count: NonNegativeInt
    asset_count: NonNegativeInt
    missing_asset_count: NonNegativeInt
    max_delivery_lag_s: StrictFloat
    created_ms: UTCMilliseconds
    type_name: Literal["gw.delivery.completeness"] = "gw.delivery.completeness"
    version: Literal["000"] = "000"

    @model_validator(mode="after")
    def check_axiom_1(self) -> "GwDeliveryCompleteness":
        """
        Axiom 1: WindowOrder
        WindowEndUnixMs SHALL be greater than WindowStartUnixMs.
        """
        if not self.window_end_unix_ms > self.window_start_unix_ms:
            raise ValueError(
                "Axiom 1 (WindowOrder) failed: WindowEndUnixMs must be greater "
                "than WindowStartUnixMs."
            )
        return self

    @model_validator(mode="after")
    def check_axiom_2(self) -> "GwDeliveryCompleteness":
        """
        Axiom 2: Accounting
        a. DeliveredCount SHALL be less than or equal to PublishedCount.
        b. MissingAssetCount SHALL be less than or equal to AssetCount.
        c. MissingAssetCount SHALL be zero if and only if DeliveredCount
        equals PublishedCount.
        """
        if self.delivered_count > self.published_count:
            raise ValueError(
                "Axiom 2a (Accounting) failed: DeliveredCount must be <= "
                "PublishedCount."
            )
        if self.missing_asset_count > self.asset_count:
            raise ValueError(
                "Axiom 2b (Accounting) failed: MissingAssetCount must be <= AssetCount."
            )
        complete = self.delivered_count == self.published_count
        if complete != (self.missing_asset_count == 0):
            raise ValueError(
                "Axiom 2c (Accounting) failed: MissingAssetCount must be zero "
                "exactly when DeliveredCount equals PublishedCount."
            )
        return self

    @model_validator(mode="after")
    def check_axiom_3(self) -> "GwDeliveryCompleteness":
        """
        Axiom 3: NonNegativeLag
        MaxDeliveryLagS SHALL be greater than or equal to zero.
        """
        if self.max_delivery_lag_s < 0:
            raise ValueError(
                "Axiom 3 (NonNegativeLag) failed: MaxDeliveryLagS must be >= 0."
            )
        return self

    @model_validator(mode="after")
    def check_axiom_4(self) -> "GwDeliveryCompleteness":
        """
        Axiom 4: DistinctEnds
        Source and Sink SHALL differ.
        """
        if self.source == self.sink:
            raise ValueError(
                "Axiom 4 (DistinctEnds) failed: Source and Sink must differ."
            )
        return self
