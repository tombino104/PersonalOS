import sqlite3
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from .. import push
from .deps import get_conn, get_now
from .errors import ApiError

router = APIRouter(prefix="/push")


class Keys(BaseModel):
    model_config = ConfigDict(extra="forbid")

    p256dh: str
    auth: str


class Endpoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint: str


class TestMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["reminder", "quote"] = "reminder"
    delay: int = Field(0, ge=0, le=60)


class Subscription(Endpoint):
    keys: Keys | None = None


@router.get("")
def status(conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return {"public_key": push.public_key(conn), "devices": push.device_count(conn)}


@router.post("/subscriptions", status_code=201)
def subscribe(
    body: Subscription, conn: sqlite3.Connection = Depends(get_conn), now: datetime = Depends(get_now)
) -> dict:
    keys = (body.keys.p256dh, body.keys.auth) if body.keys else None
    try:
        push.subscribe(conn, body.endpoint, now, keys)
    except push.InvalidEndpoint as error:
        raise ApiError(422, "invalid_endpoint", str(error)) from None
    except push.InvalidKeys as error:
        raise ApiError(422, "invalid_keys", str(error)) from None
    return {"devices": push.device_count(conn)}


@router.post("/subscriptions/remove")
def unsubscribe(body: Endpoint, conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    push.unsubscribe(conn, body.endpoint)
    return {"devices": push.device_count(conn)}


@router.post("/test")
async def test(
    background: BackgroundTasks,
    body: TestMessage | None = None,
    conn: sqlite3.Connection = Depends(get_conn),
    now: datetime = Depends(get_now),
) -> dict:
    message = {"kind": "quote"} if body and body.kind == "quote" else None
    if body and body.delay:
        background.add_task(push.send_later, body.delay, message)
        return {"scheduled": body.delay}
    results = await run_in_threadpool(push.send_each, conn, now, message)
    return {
        "sent": sum(1 for status in results if 200 <= status < 300),
        "failed": [status for status in results if not 200 <= status < 300],
    }
