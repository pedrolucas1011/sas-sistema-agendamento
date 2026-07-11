import bcrypt
import uuid
from sqlalchemy import create_engine, Column, String, Integer, Float, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()

# ==========================================
# 1. ORM: MAPEAMENTO DAS TABELAS
# ==========================================

class UsuarioDB(Base):
    __tablename__ = 'usuarios'
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    nome = Column(String, nullable=False)
    email = Column(String, nullable=False, unique=True)
    senha_hash = Column(String, nullable=False)  # Aqui salva o Hash seguro
    cpf = Column(String, nullable=False, unique=True)
    telefone = Column(String, nullable=False)
    cargo = Column(String, nullable=False)
    ativo = Column(Integer, default=1)

class EstabelecimentoDB(Base):
    __tablename__ = 'estabelecimentos'
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    nome = Column(String, nullable=False)
    descricao = Column(String, nullable=False)
    endereco = Column(String, nullable=False)
    administrador_id = Column(String, ForeignKey('usuarios.id'), nullable=False)

class ServicoDB(Base):
    __tablename__ = 'servicos'
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    nome = Column(String, nullable=False)
    descricao = Column(String, nullable=False)
    preco = Column(Float, nullable=False)
    duracao_minutos = Column(Integer, nullable=False)
    estabelecimento_id = Column(String, ForeignKey('estabelecimentos.id'), nullable=False)

class ProfissionalDB(Base):
    __tablename__ = 'profissionais'
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    usuario_id = Column(String, ForeignKey('usuarios.id'), nullable=False)
    estabelecimento_id = Column(String, ForeignKey('estabelecimentos.id'), nullable=False)
    especialidade = Column(String, nullable=False)
    ativo = Column(Integer, default=1)

class AgendamentoDB(Base):
    __tablename__ = 'agendamentos'
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    cliente_id = Column(String, ForeignKey('usuarios.id'), nullable=False)
    profissional_id = Column(String, ForeignKey('profissionais.id'), nullable=False)
    servico_id = Column(String, ForeignKey('servicos.id'), nullable=False)
    estabelecimento_id = Column(String, ForeignKey('estabelecimentos.id'), nullable=False)
    data_hora_inicio = Column(String, nullable=False)
    data_hora_fim = Column(String, nullable=False)
    status = Column(String, nullable=False)
    observacoes = Column(String, nullable=True)
    comprovante_codigo = Column(String, nullable=False)


# ==========================================
# 2. PADRÃO SINGLETON (Instância Única de Conexão)
# ==========================================
class DatabaseSingleton:
    _instance = None

    def __new__(cls, db_path="sqlite:///sas_agendamentos.db"):
        if cls._instance is None:
            cls._instance = super(DatabaseSingleton, cls).__new__(cls)
            # connect_args={"check_same_thread": False} é necessário para o FastAPI trabalhar com Threads com segurança
            cls._instance.engine = create_engine(db_path, connect_args={"check_same_thread": False})
            cls._instance.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls._instance.engine)
            
            # Cria o arquivo .db e as tabelas automaticamente se não existirem
            Base.metadata.create_all(bind=cls._instance.engine)
        return cls._instance


# ==========================================
# 3. PADRÃO FACTORY + SEGURANÇA (Criptografia)
# ==========================================
class UsuarioFactory:
    @staticmethod
    def criar_usuario_db(dados_entrada) -> UsuarioDB:
        # Gera o hash seguro da senha usando o bcrypt
        salt = bcrypt.gensalt()
        senha_criptografada = bcrypt.hashpw(dados_entrada.senha.encode('utf-8'), salt).decode('utf-8')
        
        return UsuarioDB(
            nome=dados_entrada.nome,
            email=dados_entrada.email,
            senha_hash=senha_criptografada,  # Passa o hash gerado para a coluna correta
            cpf=dados_entrada.cpf,
            telefone=dados_entrada.telefone,
            cargo=dados_entrada.cargo,
            ativo=1
        )