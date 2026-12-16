"""Admin-only usage summary (spec 003, contracts/usage-api.md)."""
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Integer, case, func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_admin
from app.models import UsageEvent, User
from app.schemas import UsageGroupOut, UsageSummaryOut, UsageTotalsOut

router = APIRouter(prefix="/usage", tags=["usage"])

MAX_RANGE_DAYS = 366
DEFAULT_RANGE_DAYS = 30


def _as_float(value) -> float | None:
    return None if value is None else float(value)


def _totals_row(row) -> dict:
    calls, in_tok, out_tok, cost, unpriced = row
    calls = int(calls or 0)
    unpriced = int(unpriced or 0)
    return {
        "calls": calls,
        "input_tokens": int(in_tok or 0),
        "output_tokens": int(out_tok or 0),
        # Cost is empty when every call in the group is unpriced (contract).
        "cost_usd": None if calls and unpriced == calls else _as_float(cost),
        "unpriced_calls": unpriced,
    }


def _aggregate(db: Session, start: datetime, end: datetime, group_cols: list, extra_select: list):
    totals_expr = [
        func.count(UsageEvent.id),
        func.coalesce(func.sum(UsageEvent.input_tokens), 0),
        func.coalesce(func.sum(UsageEvent.output_tokens), 0),
        func.sum(UsageEvent.cost_usd),
        func.sum(case((UsageEvent.cost_usd.is_(None), 1), else_=0).cast(Integer)),
    ]
    stmt = select(*extra_select, *totals_expr).where(
        UsageEvent.created_at >= start, UsageEvent.created_at < end
    )
    if group_cols:
        stmt = stmt.group_by(*group_cols).order_by(*group_cols)
    return db.execute(stmt).all()


@router.get("/summary", response_model=UsageSummaryOut, response_model_by_alias=True)
def usage_summary(
    from_: date | None = Query(None, alias="from"),
    to: date | None = None,
    group_by: Literal["user", "model", "day"] = "model",
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    today = datetime.now(timezone.utc).date()
    to = to or today
    from_ = from_ or (to - timedelta(days=DEFAULT_RANGE_DAYS - 1))
    if from_ > to:
        raise HTTPException(400, "'from' must be on or before 'to'")
    if (to - from_).days > MAX_RANGE_DAYS:
        raise HTTPException(400, f"Range cannot exceed {MAX_RANGE_DAYS} days")

    start = datetime.combine(from_, time.min, tzinfo=timezone.utc)
    end = datetime.combine(to + timedelta(days=1), time.min, tzinfo=timezone.utc)

    total_row = _aggregate(db, start, end, [], [])[0]
    totals = UsageTotalsOut(**_totals_row(total_row))

    groups: list[UsageGroupOut] = []
    if group_by == "model":
        rows = _aggregate(db, start, end, [UsageEvent.provider, UsageEvent.model],
                          [UsageEvent.provider, UsageEvent.model])
        for row in rows:
            provider, model, *agg = row
            groups.append(UsageGroupOut(key=f"{provider}:{model}", label=f"{provider} / {model}",
                                        **_totals_row(agg)))
    elif group_by == "user":
        rows = _aggregate(db, start, end, [UsageEvent.user_id, UsageEvent.user_email],
                          [UsageEvent.user_id, UsageEvent.user_email])
        for row in rows:
            user_id, email, *agg = row
            groups.append(UsageGroupOut(
                key=None if user_id is None else str(user_id),
                label=email or "(background)",
                **_totals_row(agg),
            ))
    else:  # day: grouped in Python so the UTC day boundary is explicit on every database
        events = db.execute(
            select(UsageEvent.created_at, UsageEvent.input_tokens, UsageEvent.output_tokens,
                   UsageEvent.cost_usd)
            .where(UsageEvent.created_at >= start, UsageEvent.created_at < end)
        ).all()
        buckets: dict[date, list] = defaultdict(list)
        for created_at, in_tok, out_tok, cost in events:
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            buckets[created_at.astimezone(timezone.utc).date()].append((in_tok, out_tok, cost))
        for day in sorted(buckets):
            items = buckets[day]
            calls = len(items)
            unpriced = sum(1 for *_, cost in items if cost is None)
            priced = [cost for *_, cost in items if cost is not None]
            groups.append(UsageGroupOut(
                key=day.isoformat(), label=day.isoformat(), calls=calls,
                input_tokens=sum(i for i, _, _ in items), output_tokens=sum(o for _, o, _ in items),
                cost_usd=None if unpriced == calls else float(sum(priced)),
                unpriced_calls=unpriced,
            ))

    return UsageSummaryOut(**{"from": from_, "to": to, "group_by": group_by,
                              "totals": totals, "groups": groups})
