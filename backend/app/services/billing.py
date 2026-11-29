import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.models.all_models import PricingRule


OVERNIGHT_POLICIES = {"disabled", "single", "per_night"}


def _midnight_count(entry: datetime, exit: datetime) -> int:
    if exit <= entry:
        return 0
    midnight = datetime.combine(entry.date() + timedelta(days=1), datetime.min.time())
    if entry.tzinfo is not None:
        midnight = midnight.replace(tzinfo=entry.tzinfo)
    count = 0
    while midnight <= exit:
        count += 1
        midnight += timedelta(days=1)
    return count


def _billing_days(entry: datetime, exit: datetime) -> int:
    if exit <= entry:
        return 0
    return max(1, (exit.date() - entry.date()).days + 1)

def calculate(db, category_id:int, entry:datetime, exit:datetime)->dict:
    rule=db.query(PricingRule).filter(PricingRule.category_id==category_id, PricingRule.is_active==True).first()
    if rule is None:
        raise ValueError("No active pricing rule is configured for this vehicle category")
    try:
        rate=float(rule.hourly_rate)
        grace=int(rule.grace_period_minutes)
        minimum=float(rule.min_charge)
        daily=float(rule.daily_max_charge) if rule.daily_max_charge is not None else 0.0
        overnight=float(rule.overnight_charge) if rule.overnight_charge is not None else 0.0
        policy=getattr(rule, "overnight_policy", "per_night")
    except (TypeError, ValueError) as exc:
        raise ValueError("The active pricing rule contains invalid billing values") from exc
    if rate < 0 or grace < 0 or minimum < 0 or daily < 0 or overnight < 0:
        raise ValueError("The active pricing rule contains invalid billing values")
    if policy not in OVERNIGHT_POLICIES:
        raise ValueError("The active pricing rule has an invalid overnight pricing policy")

    if entry.tzinfo is not None and exit.tzinfo is not None:
        local_zone=ZoneInfo("Asia/Dhaka")
        entry=entry.astimezone(local_zone).replace(tzinfo=None)
        exit=exit.astimezone(local_zone).replace(tzinfo=None)

    mins=max(0,int((exit-entry).total_seconds()/60))
    if exit < entry:
        raise ValueError("Exit timestamp cannot be before entry timestamp")
    if mins<=grace:
        hourly_amount=0.0
    else:
        billable_hours=math.ceil((mins-grace)/60)
        hourly_amount=billable_hours*rate
        hourly_amount=max(minimum,hourly_amount)

    days=_billing_days(entry, exit)
    if daily>0:
        hourly_amount=min(hourly_amount,daily*days)

    midnight_count=_midnight_count(entry, exit)
    if policy=="disabled" or overnight<=0:
        overnight_amount=0.0
    elif policy=="single":
        overnight_amount=overnight if midnight_count>0 else 0.0
    else:
        overnight_amount=overnight*midnight_count

    amount=hourly_amount+overnight_amount
    if daily>0:
        amount=min(amount,daily*days)

    return {
        "minutes":mins,
        "amount":round(amount,2),
        "hourly_amount":round(hourly_amount,2),
        "overnight_amount":round(overnight_amount,2),
        "overnight_count":midnight_count,
        "overnight_policy":policy,
        "billing_days":days,
        "rate":rate,
        "grace":grace,
    }
