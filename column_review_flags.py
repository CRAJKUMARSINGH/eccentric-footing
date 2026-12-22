"""Screen column warnings for review. Never issue a design verdict."""
from decimal import Decimal, InvalidOperation

STEEL_CEILING = Decimal("4.0")


def column_review_flags(steel_percent, interaction, project_limit=STEEL_CEILING):
    """Inputs are percentages and a verified concurrent biaxial utilization."""
    def parse(value):
        try:
            return Decimal(str(value))
        except InvalidOperation:
            return None

    steel, ratio, limit = map(parse, (steel_percent, interaction, project_limit))
    flags = []
    if limit is None or not limit.is_finite() or limit <= 0:
        flags.append("missing or invalid project limit")
    if steel is None or not steel.is_finite() or steel <= 0:
        flags.append("missing or invalid steel percentage")
    elif steel > STEEL_CEILING or (limit is not None and limit.is_finite() and steel > limit):
        flags.append("steel ceiling exceeded")
    if ratio is None or not ratio.is_finite() or ratio < 0:
        flags.append("final biaxial interaction unverified")
    elif ratio > 1:
        flags.append("biaxial interaction exceeded")
    return flags
