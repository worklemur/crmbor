from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.funnel import BotScenario, BotScenarioNode

ALLOWED_NODE_TYPES = frozenset(
    {
        "message",
        "question",
        "question_text",
        "show_links",
        "schedule_followups",
        "offer_booking",
        "end",
    }
)


def validate_scenario_nodes(nodes: list[dict[str, Any]]) -> None:
    """Проверка графа нод. Бросает ValueError с пояснением для 422."""
    if not nodes:
        raise ValueError("Сценарий должен содержать хотя бы одну ноду")
    seen_keys: set[str] = set()
    for n in nodes:
        nk = str(n.get("node_key", "")).strip()[:64]
        if not nk:
            raise ValueError("У каждой ноды должен быть непустой node_key")
        if nk in seen_keys:
            raise ValueError(f"Дублирующийся node_key: {nk}")
        seen_keys.add(nk)
    all_keys = seen_keys

    for n in nodes:
        nk = str(n.get("node_key", "")).strip()[:64]
        t = str(n.get("type", "message")).strip()[:32]
        if t not in ALLOWED_NODE_TYPES:
            raise ValueError(f"Недопустимый type «{t}» у ноды «{nk}»")
        payload = n.get("payload") if isinstance(n.get("payload"), dict) else {}
        refs: list[str] = []

        if t in ("message", "show_links", "schedule_followups", "offer_booking"):
            nx = payload.get("next")
            if nx is not None and str(nx).strip():
                refs.append(str(nx).strip())
        elif t == "question":
            choices = list(payload.get("choices") or [])
            if not choices:
                raise ValueError(f"Нода «{nk}» типа question: нужен непустой choices")
            for c in choices:
                if not isinstance(c, dict):
                    continue
                cid = c.get("id")
                if cid is None or str(cid).strip() == "":
                    raise ValueError(f"Нода «{nk}»: у choice нужен id")
                nxt = c.get("next")
                if not nxt or not str(nxt).strip():
                    raise ValueError(f"Нода «{nk}»: у choice {cid} нужен next")
                refs.append(str(nxt).strip())
        elif t == "question_text":
            nxt = payload.get("next")
            if not nxt or not str(nxt).strip():
                raise ValueError(f"Нода «{nk}» типа question_text: в payload нужен next")
            refs.append(str(nxt).strip())
        elif t == "end":
            pass

        for ref in refs:
            if ref not in all_keys:
                raise ValueError(f"Нода «{nk}»: ссылка next/next в choice указывает на неизвестный «{ref}»")


async def list_scenarios(session: AsyncSession) -> list[BotScenario]:
    r = await session.execute(select(BotScenario).order_by(BotScenario.id.desc()))
    return list(r.scalars().all())


async def get_scenario(session: AsyncSession, scenario_id: int) -> BotScenario | None:
    return await session.get(BotScenario, scenario_id)


async def get_scenario_with_nodes(
    session: AsyncSession, scenario_id: int
) -> tuple[BotScenario | None, list[BotScenarioNode]]:
    sc = await get_scenario(session, scenario_id)
    if sc is None:
        return None, []
    r = await session.execute(
        select(BotScenarioNode)
        .where(BotScenarioNode.scenario_id == scenario_id)
        .order_by(BotScenarioNode.sort_order, BotScenarioNode.id)
    )
    return sc, list(r.scalars().all())


async def patch_scenario(
    session: AsyncSession,
    scenario_id: int,
    *,
    name: str | None = None,
    is_default: bool | None = None,
    is_active: bool | None = None,
) -> BotScenario | None:
    sc = await get_scenario(session, scenario_id)
    if sc is None:
        return None
    if name is not None:
        sc.name = name[:255]
    if is_default is not None:
        if is_default:
            r = await session.execute(select(BotScenario).where(BotScenario.id != sc.id))
            for other in r.scalars().all():
                other.is_default = False
        sc.is_default = is_default
    if is_active is not None:
        sc.is_active = is_active
    return sc


async def create_scenario(
    session: AsyncSession,
    *,
    name: str,
    is_default: bool = False,
    is_active: bool = True,
) -> BotScenario:
    if is_default:
        r = await session.execute(select(BotScenario))
        for other in r.scalars().all():
            other.is_default = False
    sc = BotScenario(name=name[:255], is_default=is_default, is_active=is_active)
    session.add(sc)
    await session.flush()
    return sc


async def delete_scenario(session: AsyncSession, scenario_id: int) -> bool:
    sc = await get_scenario(session, scenario_id)
    if sc is None:
        return False
    if sc.is_default:
        raise ValueError("Нельзя удалить сценарий, помеченный как сценарий по умолчанию")
    await session.execute(delete(BotScenario).where(BotScenario.id == scenario_id))
    await session.flush()
    return True


async def replace_scenario_nodes(
    session: AsyncSession,
    scenario_id: int,
    nodes: list[dict[str, Any]],
) -> None:
    validate_scenario_nodes(nodes)
    await session.execute(delete(BotScenarioNode).where(BotScenarioNode.scenario_id == scenario_id))
    for i, n in enumerate(nodes):
        session.add(
            BotScenarioNode(
                scenario_id=scenario_id,
                node_key=str(n.get("node_key", ""))[:64],
                type=str(n.get("type", "message"))[:32],
                payload=n.get("payload") if isinstance(n.get("payload"), dict) else {},
                sort_order=int(n.get("sort_order", i)),
            )
        )
    await session.flush()
