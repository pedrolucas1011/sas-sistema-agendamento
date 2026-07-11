from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime, time
from typing import Literal

class UsuarioEntrada(BaseModel):
    nome: str
    email: str
    senha: str
    cpf: str
    telefone: str
    cargo: Literal["ADMINISTRADOR", "PROFISSIONAL", "CLIENTE"]

class Usuario(BaseModel):
    id: str
    nome: str
    email: str
    cpf: str
    telefone: str
    cargo: str
    ativo: bool

class EstabelecimentoEntrada(BaseModel):
    nome: str
    descricao: str
    endereco: str
    administrador_id: str

class Estabelecimento(EstabelecimentoEntrada):
    id: str

class ServicoEntrada(BaseModel):
    nome: str
    descricao: str
    preco: float = Field(..., ge=0)
    duracao_minutos: int
    estabelecimento_id: str

class Servico(ServicoEntrada):
    id: str

class ProfissionalEntrada(BaseModel):
    usuario_id: str
    estabelecimento_id: str
    especialidade: str

class Profissional(ProfissionalEntrada):
    id: str
    ativo: bool

class DisponibilidadeEntrada(BaseModel):
    dia_semana: str 
    hora_inicio: time
    hora_fim: time

class Disponibilidade(DisponibilidadeEntrada):
    id: str
    profissional_id: str

class AgendamentoEntrada(BaseModel):
    cliente_id: str
    profissional_id: str
    servico_id: str
    estabelecimento_id: str
    data_hora_inicio: datetime
    observacoes: Optional[str] = None

class Agendamento(AgendamentoEntrada):
    id: str
    status: str
    data_hora_fim: datetime
    comprovante_codigo: str