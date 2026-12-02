from fastapi import HTTPException

from app.core.constants import SeedConstants
from app.data.usuario_data import UsuarioData


def assert_catalog_permission(actor):
    if actor.id_perfil not in (SeedConstants.ADMIN.PERFIL_ID, SeedConstants.VENDEDOR.PERFIL_ID):
        raise HTTPException(403, "Apenas Administrador ou Vendedor pode gerenciar catalogo")


def owner_filter(actor):
    assert_catalog_permission(actor)
    return None if actor.id_perfil == SeedConstants.ADMIN.PERFIL_ID else actor.id


def require_owner(actor, entity):
    assert_catalog_permission(actor)
    if actor.id_perfil != SeedConstants.ADMIN.PERFIL_ID and entity.id_vendedor != actor.id:
        # Nao expor existencia de registros de outro vendedor.
        raise HTTPException(404, "Registro nao encontrado")


def resolve_owner(db, actor, requested_owner):
    assert_catalog_permission(actor)
    if actor.id_perfil == SeedConstants.VENDEDOR.PERFIL_ID:
        if requested_owner is not None and requested_owner != actor.id:
            raise HTTPException(403, "Vendedor nao pode cadastrar para terceiros")
        return actor.id

    if not requested_owner:
        raise HTTPException(400, "Administrador deve informar id_vendedor")
    owner = UsuarioData.get_by_id(db, requested_owner)
    if owner is None or owner.id_perfil != SeedConstants.VENDEDOR.PERFIL_ID:
        raise HTTPException(400, "Vendedor informado nao existe ou esta inativo")
    return requested_owner
