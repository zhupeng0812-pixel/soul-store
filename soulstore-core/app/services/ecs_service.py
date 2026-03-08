import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.ecs import EcsInstance, EcsSshCredential
from app.models.shell import Shell
from app.schemas.ecs import EcsCreate, EcsSshConfig, EcsUpdate
from app.utils.crypto import decrypt_credential, encrypt_credential


def _encrypt_ssh_from_config(ssh: EcsSshConfig) -> tuple[str | None, str | None, str | None]:
    enc_pwd = encrypt_credential(ssh.password) if ssh.password else None
    enc_key = encrypt_credential(ssh.private_key) if ssh.private_key else None
    enc_phrase = encrypt_credential(ssh.passphrase) if ssh.passphrase else None
    return enc_pwd, enc_key, enc_phrase


async def create_ecs(
    db: AsyncSession,
    data: EcsCreate,
    owner_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> EcsInstance:
    ecs = EcsInstance(
        name=data.name,
        description=data.description,
        provider=data.provider,
        region=data.region,
        instance_id=data.instance_id,
        instance_type=data.instance_type,
        image_id=data.image_id,
        network=data.network or {},
        hardware=data.hardware or {},
        ssh_host=data.ssh.host,
        ssh_port=data.ssh.port,
        ssh_username=data.ssh.username,
        ssh_auth_type=data.ssh.auth_type,
        status="unknown",
        shell_id=None,
        org_id=org_id,
        owner_id=owner_id,
        tags=data.tags or [],
    )
    db.add(ecs)
    await db.flush()

    enc_pwd, enc_key, enc_phrase = _encrypt_ssh_from_config(data.ssh)
    cred = EcsSshCredential(
        ecs_id=ecs.id,
        encrypted_password=enc_pwd,
        encrypted_private_key=enc_key,
        encrypted_passphrase=enc_phrase,
    )
    db.add(cred)
    await db.flush()
    return ecs


async def get_ecs(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
) -> EcsInstance | None:
    result = await db.execute(
        select(EcsInstance).where(EcsInstance.id == ecs_id)
    )
    ecs = result.scalar_one_or_none()
    if not ecs:
        return None
    if org_id is not None and ecs.org_id is not None and ecs.org_id != org_id:
        return None
    if owner_id is not None and ecs.owner_id != owner_id:
        return None
    return ecs


async def list_ecs(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    limit: int = 20,
    offset: int = 0,
    status_filter: str | None = None,
    tag_filter: str | None = None,
    search: str | None = None,
) -> list[EcsInstance]:
    q = select(EcsInstance).order_by(EcsInstance.updated_at.desc())
    if org_id is not None:
        q = q.where((EcsInstance.org_id == org_id) | (EcsInstance.org_id.is_(None)))
    if owner_id is not None:
        q = q.where(EcsInstance.owner_id == owner_id)
    if status_filter:
        q = q.where(EcsInstance.status == status_filter)
    if tag_filter:
        q = q.where(EcsInstance.tags.contains([tag_filter]))
    if search:
        q = q.where(EcsInstance.name.ilike(f"%{search}%"))
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def update_ecs(
    db: AsyncSession,
    ecs: EcsInstance,
    data: EcsUpdate,
) -> EcsInstance:
    if data.name is not None:
        ecs.name = data.name
    if data.description is not None:
        ecs.description = data.description
    if data.region is not None:
        ecs.region = data.region
    if data.instance_id is not None:
        ecs.instance_id = data.instance_id
    if data.instance_type is not None:
        ecs.instance_type = data.instance_type
    if data.image_id is not None:
        ecs.image_id = data.image_id
    if data.network is not None:
        ecs.network = data.network
    if data.hardware is not None:
        ecs.hardware = data.hardware
    if data.tags is not None:
        ecs.tags = data.tags
    if data.status is not None:
        ecs.status = data.status
    if data.ssh is not None:
        ecs.ssh_host = data.ssh.host
        ecs.ssh_port = data.ssh.port
        ecs.ssh_username = data.ssh.username
        ecs.ssh_auth_type = data.ssh.auth_type
        enc_pwd, enc_key, enc_phrase = _encrypt_ssh_from_config(data.ssh)
        result = await db.execute(
            select(EcsSshCredential).where(EcsSshCredential.ecs_id == ecs.id)
        )
        cred = result.scalar_one_or_none()
        if cred:
            if enc_pwd is not None:
                cred.encrypted_password = enc_pwd
            if enc_key is not None:
                cred.encrypted_private_key = enc_key
            if enc_phrase is not None:
                cred.encrypted_passphrase = enc_phrase
        else:
            cred = EcsSshCredential(
                ecs_id=ecs.id,
                encrypted_password=enc_pwd,
                encrypted_private_key=enc_key,
                encrypted_passphrase=enc_phrase,
            )
            db.add(cred)
    await db.flush()
    return ecs


async def delete_ecs(db: AsyncSession, ecs: EcsInstance) -> None:
    if ecs.shell_id is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ECS is registered as a shell, unregister the shell first",
        )
    # Check for shells that reference this ECS via ecs_id (reverse FK without CASCADE)
    linked_shell = await db.scalar(
        select(Shell).where(Shell.ecs_id == ecs.id).limit(1)
    )
    if linked_shell is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"ECS is linked to shell「{linked_shell.name}」, unlink the shell first",
        )
    await db.delete(ecs)
    await db.flush()


async def get_ssh_credentials(
    db: AsyncSession,
    ecs_id: uuid.UUID,
) -> tuple[str, int, str, str, str | None, str | None, str | None]:
    """Return (host, port, username, auth_type, password, private_key, passphrase)."""
    result = await db.execute(
        select(EcsInstance, EcsSshCredential)
        .join(EcsSshCredential, EcsInstance.id == EcsSshCredential.ecs_id)
        .where(EcsInstance.id == ecs_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    ecs, cred = row
    password = decrypt_credential(cred.encrypted_password or "") or None
    private_key = decrypt_credential(cred.encrypted_private_key or "") or None
    passphrase = decrypt_credential(cred.encrypted_passphrase or "") or None
    return (
        ecs.ssh_host,
        ecs.ssh_port,
        ecs.ssh_username,
        ecs.ssh_auth_type,
        password,
        private_key,
        passphrase,
    )
