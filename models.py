# models.py
from pydantic import BaseModel
from typing import Optional

class UsuarioSchema(BaseModel):
    nome: str
    email: str
    senha: str
    cpf: str
    telefone: str
    cargo: str

class EstabelecimentoSchema(BaseModel):
    nome: str
    descricao: str
    endereco: str
    administrador_id: str

class ServicoSchema(BaseModel):
    nome: str
    descricao: str
    preco: float
    duracao_minutos: int
    estabelecimento_id: str

class ProfissionalSchema(BaseModel):
    usuario_id: str
    estabelecimento_id: str
    especialidade: str

class AgendamentoSchema(BaseModel):
    cliente_id: str
    profissional_id: str
    servico_id: str
    estabelecimento_id: str
    data_hora_inicio: str
    observacoes: Optional[str] = None