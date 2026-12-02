class DeleteConstants:
    ATIVO = "F"
    DELETADO = "T"


class MessageConstants:
    CAMPO_OBRIGATORIO = "Campo obrigatório: "
    SEM_PERMISSAO = "Usuário sem permissão para executar ação!"
    NAO_ENCONTRADO = "Não encontrado!"
    NENHUMA_ALTERACAO = "Nenhuma alteração realizada"
    NAO_EXCLUIR = "Registro padrão do sistema não pode ser excluído"
    NAO_ALTERAR = "Registro padrão do sistema não pode ser alterado"


class SeedConstants:
    class SYSTEM:
        USER = "System"

    class ADMIN:
        PERFIL_ID = "001"
        PERFIL_DESCRICAO = "Admin"
        USUARIO_ID = "001"

    class VENDEDOR:
        PERFIL_ID = "002"
        PERFIL_DESCRICAO = "Vendedor"

    class COMPRADOR:
        PERFIL_ID = "003"
        PERFIL_DESCRICAO = "Comprador"


class EntityConstants:
    PERFIL = "Perfil"
    USUARIO = "Usuário"


class FieldConstants:
    DESCRICAO = "Descrição"
    NOME = "Nome"
    DT_NASCIMENTO = "Data de Nascimento"
    EMAIL = "Email"
    TELEFONE = "Telefone"
    SENHA = "Senha"
    ALTERAR_SENHA = "Alterar Senha"
    PERFIL = "Perfil"
