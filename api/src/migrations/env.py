from logging.config import fileConfig
from alembic import context
from sqlalchemy import engine_from_config, pool
from app.core.database import normalized_database_url
from app.core.database import Base
from app.model.perfil_model import PerfilModel  # noqa: F401
from app.model.usuario_model import UsuarioModel  # noqa: F401
from app.model.produto_model import ProdutoModel  # noqa: F401
from app.model.premio_model import PremioModel  # noqa: F401
from app.model.rifa_model import RifaModel, BilheteModel, ReservaModel, RifaProrrogacaoModel  # noqa: F401

from app.model.resultado_model import ExtracaoModel, RifaPremioModel  # noqa: F401

from app.model.apuracao_model import ApuracaoSimuladaModel, ApuracaoSimuladaPosicaoModel, RifaExtracaoHistoricoModel  # noqa: F401

from app.model.resultado_digitado_model import ResultadoDigitadoModel  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", normalized_database_url.replace("%", "%%"))
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata

def run_migrations_offline():
    context.configure(url=normalized_database_url, target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online():
    connectable = engine_from_config(config.get_section(config.config_ini_section), prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
