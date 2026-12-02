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
        # Credenciais, telefone e dados pessoais nao sao constantes.
        # O administrador e criado em app.seed.initial_data via SYS_USER_ADMIN.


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
