from enum import Enum

from fastapi import HTTPException, status


class LegacyRetirementCode(str, Enum):
    EVALUATION = "legacy_evaluation_domain_retired"
    REWARD = "legacy_reward_domain_retired"
    PAYMENT = "legacy_evaluation_payment_retired"


def retired(code: LegacyRetirementCode) -> None:
    subject = {
        LegacyRetirementCode.EVALUATION: "student evaluation activity",
        LegacyRetirementCode.REWARD: "student reward activity",
        LegacyRetirementCode.PAYMENT: "student evaluation-fee activity",
    }[code]
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail={
            "reason_code": code.value,
            "message": (
                f"New {subject} is permanently retired. Historical records remain available "
                "in the authenticated Legacy Archive. WOLVS Lab membership and any future Desk "
                "compensation are separate domains."
            ),
            "legacy": True,
            "read_only": True,
        },
    )
