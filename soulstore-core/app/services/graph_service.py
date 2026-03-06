"""Graph data assembly service."""

from __future__ import annotations

import uuid

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.soul import Soul
from app.models.shell import Shell
from app.models.openclaw_instance import OpenClawInstance
from app.models.ecs import EcsInstance
from app.models.possession import Possession
from app.models.organization import Organization
from app.models.department import Department
from app.schemas.graph import GraphNode, GraphEdge, GraphResponse


async def get_topology(
    db: AsyncSession,
    org_id: uuid.UUID | None,
    center_type: str | None = None,
    center_id: uuid.UUID | None = None,
) -> GraphResponse:
    """Build topology graph: User -> Soul -> Shell -> ECS."""
    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []
    seen_nodes: set[str] = set()

    def add_node(node_id: str, node_type: str, label: str, data: dict) -> None:
        if node_id not in seen_nodes:
            seen_nodes.add(node_id)
            nodes.append(GraphNode(id=node_id, type=node_type, label=label, data=data))

    edge_counter = 0

    def add_edge(source: str, target: str, edge_type: str) -> None:
        nonlocal edge_counter
        edge_counter += 1
        edges.append(GraphEdge(id=f"e{edge_counter}", source=source, target=target, type=edge_type))

    # --- If center mode, only fetch related entities ---
    if center_type and center_id:
        return await _focused_topology(db, org_id, center_type, center_id, add_node, add_edge, nodes, edges)

    # --- Full topology ---
    # 1. Souls (filtered by org)
    q_souls = select(Soul)
    if org_id:
        q_souls = q_souls.where(Soul.org_id == org_id)
    souls = (await db.execute(q_souls)).scalars().all()

    soul_ids = set()
    owner_ids = set()
    for s in souls:
        nid = f"soul-{s.id}"
        add_node(nid, "soul", s.name, {"version": s.version, "visibility": getattr(s, "visibility", "public")})
        soul_ids.add(s.id)
        owner_ids.add(s.owner_id)

    # 2. Users (soul owners)
    if owner_ids:
        users = (await db.execute(select(User).where(User.id.in_(owner_ids)))).scalars().all()
        for u in users:
            nid = f"user-{u.id}"
            add_node(nid, "user", u.display_name or u.username, {"status": u.status, "avatar": u.avatar})

    # Add owns edges
    for s in souls:
        add_edge(f"user-{s.owner_id}", f"soul-{s.id}", "owns")

    # 3. Shells (filtered by org)
    q_shells = select(Shell)
    if org_id:
        q_shells = q_shells.where(Shell.org_id == org_id)
    shells = (await db.execute(q_shells)).scalars().all()

    shell_ids = set()
    ecs_ids = set()
    for sh in shells:
        nid = f"shell-{sh.id}"
        add_node(nid, "shell", sh.name, {
            "shell_type": sh.shell_type,
            "agent_type": sh.agent_type,
        })
        shell_ids.add(sh.id)
        if sh.ecs_id:
            ecs_ids.add(sh.ecs_id)
        # Direct soul_id link
        if sh.soul_id and sh.soul_id in soul_ids:
            add_edge(f"soul-{sh.soul_id}", f"shell-{sh.id}", "bound")

    # 4. Possessions (M:N soul <-> shell)
    if soul_ids and shell_ids:
        possessions = (await db.execute(
            select(Possession).where(
                Possession.soul_id.in_(soul_ids),
                Possession.shell_id.in_(shell_ids),
            )
        )).scalars().all()
        for p in possessions:
            add_edge(f"soul-{p.soul_id}", f"shell-{p.shell_id}", "possesses")

    # 5. OpenClaw details (enrich shell nodes)
    if shell_ids:
        oc_instances = (await db.execute(
            select(OpenClawInstance).where(OpenClawInstance.id.in_(shell_ids))
        )).scalars().all()
        for oc in oc_instances:
            nid = f"shell-{oc.id}"
            # Update existing node data
            for n in nodes:
                if n.id == nid:
                    n.data["deploy_status"] = oc.deploy_status
                    n.data["bridge_connected"] = oc.bridge_connected
                    n.type = "openclaw"
                    break

    # 6. ECS instances
    if ecs_ids:
        ecs_list = (await db.execute(
            select(EcsInstance).where(EcsInstance.id.in_(ecs_ids))
        )).scalars().all()
        for e in ecs_list:
            nid = f"ecs-{e.id}"
            add_node(nid, "ecs", e.name, {
                "status": e.status,
                "provider": e.provider,
                "ssh_host": e.ssh_host,
                "region": e.region,
            })

    # Shell -> ECS edges
    for sh in shells:
        if sh.ecs_id and f"ecs-{sh.ecs_id}" in seen_nodes:
            add_edge(f"shell-{sh.id}", f"ecs-{sh.ecs_id}", "runs_on")

    return GraphResponse(nodes=nodes, edges=edges)


async def _focused_topology(
    db: AsyncSession,
    org_id: uuid.UUID | None,
    center_type: str,
    center_id: uuid.UUID,
    add_node,
    add_edge,
    nodes: list[GraphNode],
    edges: list[GraphEdge],
) -> GraphResponse:
    """Build focused view around a single entity."""
    if center_type == "soul":
        soul = (await db.execute(select(Soul).where(Soul.id == center_id))).scalar_one_or_none()
        if not soul:
            return GraphResponse(nodes=[], edges=[])
        add_node(f"soul-{soul.id}", "soul", soul.name, {"version": soul.version})

        # Owner
        owner = (await db.execute(select(User).where(User.id == soul.owner_id))).scalar_one_or_none()
        if owner:
            add_node(f"user-{owner.id}", "user", owner.display_name or owner.username, {"status": owner.status})
            add_edge(f"user-{owner.id}", f"soul-{soul.id}", "owns")

        # Shells via possessions
        possessions = (await db.execute(
            select(Possession).where(Possession.soul_id == soul.id)
        )).scalars().all()
        shell_ids = [p.shell_id for p in possessions]

        # Also shells with direct soul_id
        direct_shells = (await db.execute(
            select(Shell).where(Shell.soul_id == soul.id)
        )).scalars().all()
        for sh in direct_shells:
            if sh.id not in shell_ids:
                shell_ids.append(sh.id)

        if shell_ids:
            shells = (await db.execute(select(Shell).where(Shell.id.in_(shell_ids)))).scalars().all()
            for sh in shells:
                add_node(f"shell-{sh.id}", "shell", sh.name, {"shell_type": sh.shell_type})
                add_edge(f"soul-{soul.id}", f"shell-{sh.id}", "possesses")
                if sh.ecs_id:
                    ecs = (await db.execute(select(EcsInstance).where(EcsInstance.id == sh.ecs_id))).scalar_one_or_none()
                    if ecs:
                        add_node(f"ecs-{ecs.id}", "ecs", ecs.name, {"status": ecs.status, "ssh_host": ecs.ssh_host})
                        add_edge(f"shell-{sh.id}", f"ecs-{ecs.id}", "runs_on")

    elif center_type == "shell":
        shell = (await db.execute(select(Shell).where(Shell.id == center_id))).scalar_one_or_none()
        if not shell:
            return GraphResponse(nodes=[], edges=[])
        add_node(f"shell-{shell.id}", "shell", shell.name, {"shell_type": shell.shell_type})

        # Soul
        if shell.soul_id:
            soul = (await db.execute(select(Soul).where(Soul.id == shell.soul_id))).scalar_one_or_none()
            if soul:
                add_node(f"soul-{soul.id}", "soul", soul.name, {"version": soul.version})
                add_edge(f"soul-{soul.id}", f"shell-{shell.id}", "bound")
                owner = (await db.execute(select(User).where(User.id == soul.owner_id))).scalar_one_or_none()
                if owner:
                    add_node(f"user-{owner.id}", "user", owner.display_name or owner.username, {"status": owner.status})
                    add_edge(f"user-{owner.id}", f"soul-{soul.id}", "owns")

        # ECS
        if shell.ecs_id:
            ecs = (await db.execute(select(EcsInstance).where(EcsInstance.id == shell.ecs_id))).scalar_one_or_none()
            if ecs:
                add_node(f"ecs-{ecs.id}", "ecs", ecs.name, {"status": ecs.status, "ssh_host": ecs.ssh_host})
                add_edge(f"shell-{shell.id}", f"ecs-{ecs.id}", "runs_on")

    return GraphResponse(nodes=nodes, edges=edges)


async def get_org_tree(
    db: AsyncSession,
    org_id: uuid.UUID,
    include_users: bool = True,
) -> GraphResponse:
    """Build organization tree: Org -> Department -> User."""
    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []
    seen_nodes: set[str] = set()

    def add_node(node_id: str, node_type: str, label: str, data: dict) -> None:
        if node_id not in seen_nodes:
            seen_nodes.add(node_id)
            nodes.append(GraphNode(id=node_id, type=node_type, label=label, data=data))

    edge_counter = 0

    def add_edge(source: str, target: str, edge_type: str) -> None:
        nonlocal edge_counter
        edge_counter += 1
        edges.append(GraphEdge(id=f"e{edge_counter}", source=source, target=target, type=edge_type))

    # 1. Organization
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if not org:
        return GraphResponse(nodes=[], edges=[])

    add_node(f"org-{org.id}", "organization", org.name, {"plan": org.plan})

    # 2. Departments
    depts = (await db.execute(
        select(Department).where(Department.org_id == org_id).order_by(Department.sort_order)
    )).scalars().all()

    dept_user_count: dict[str, int] = {}
    if include_users:
        # Get all users for this org to count per department
        users = (await db.execute(
            select(User).where(User.org_id == org_id, User.status == "active")
        )).scalars().all()
        for u in users:
            if u.department_ids:
                for did in u.department_ids:
                    dept_user_count[did] = dept_user_count.get(did, 0) + 1

    dept_leader_map: dict[str, str] = {}
    leader_ids = {d.leader_user_id for d in depts if d.leader_user_id}
    if leader_ids:
        leaders = (await db.execute(select(User).where(User.id.in_(leader_ids)))).scalars().all()
        for l in leaders:
            dept_leader_map[str(l.id)] = l.display_name or l.username

    for d in depts:
        nid = f"dept-{d.id}"
        leader_name = dept_leader_map.get(str(d.leader_user_id), "") if d.leader_user_id else ""
        add_node(nid, "department", d.name, {
            "member_count": dept_user_count.get(str(d.id), 0),
            "leader": leader_name,
            "sort_order": d.sort_order,
        })
        if d.parent_id:
            add_edge(f"dept-{d.parent_id}", nid, "contains")
        else:
            add_edge(f"org-{org.id}", nid, "contains")

    # 3. Users (optional)
    if include_users:
        for u in users:
            uid = f"user-{u.id}"
            add_node(uid, "user", u.display_name or u.username, {
                "status": u.status,
                "avatar": u.avatar,
                "type": u.type,
            })
            if u.department_ids:
                for did in u.department_ids:
                    if f"dept-{did}" in seen_nodes:
                        add_edge(f"dept-{did}", uid, "member")
            else:
                # User without department -> connect to org directly
                add_edge(f"org-{org.id}", uid, "member")

    return GraphResponse(nodes=nodes, edges=edges)
