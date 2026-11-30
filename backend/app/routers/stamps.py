from __future__ import annotations
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.db import db
from app.services.common import row_to_dict, stamp_value
from app.services.stamps import FollowChangeError, attach_ticket_stamp, reconcile_projection

router = APIRouter(tags=["在途写戳"])


class StampWrite(BaseModel):
    device_id: int
    payload: str = "业务事件"


@router.get("/写戳")
def list_stamps():
    with db() as conn:
        return [row_to_dict(r) for r in conn.execute("SELECT * FROM write_stamps ORDER BY id DESC").fetchall()]


@router.get("/写戳/复核")
def review_stamps():
    """读侧复核：逐笔给出旧/新钟快照、是否被回刷、以及落库值是否与口径自洽。"""
    with db() as conn:
        rows = [row_to_dict(r) for r in conn.execute("SELECT * FROM write_stamps ORDER BY id").fetchall()]
        for r in rows:
            r["按口径应得"] = stamp_value(r["follow"], r["old_clock_ms"], r["new_clock_ms"])
            r["历史已变"] = int(r["stamp_ms"]) != int(r["original_stamp_ms"])
        return {"戳": rows, "不自洽": reconcile_projection(conn)}


@router.post("/写戳")
def write_stamp(body: StampWrite):
    with db() as conn:
        try:
            return attach_ticket_stamp(conn, body.device_id, body.payload)
        except FollowChangeError as e:
            raise HTTPException(e.status, e.message)
