DAILY_LIMIT_CENTS = 2_000_000


class OverLimit(Exception):
    pass


class SamePerson(Exception):
    pass


def check_daily(batch_cents, paid_today_cents, limit=DAILY_LIMIT_CENTS):
    """No more than the limit leaves the account in one day, over all batches."""
    if paid_today_cents + batch_cents > limit:
        raise OverLimit(f"{batch_cents} on top of {paid_today_cents} is over {limit}")


def check_two_people(requested_by, approved_by):
    """Whoever asked for a batch cannot also approve it."""
    if requested_by.strip().lower() == approved_by.strip().lower():
        raise SamePerson(f"{approved_by} asked for this batch")
