from fastapi import FastAPI, HTTPException, Depends, Security, status
from fastapi.security.api_key import APIKeyHeader
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import List
from datetime import datetime, timedelta
import uuid

# Importações dos seus Schemas (Pydantic) e do Banco de Dados (ORM + Padrões)
from models import (
    Usuario, UsuarioEntrada, Estabelecimento, EstabelecimentoEntrada,
    Servico, ServicoEntrada, Profissional, ProfissionalEntrada,
    Agendamento, AgendamentoEntrada
)
from database import (
    DatabaseSingleton, UsuarioDB, EstabelecimentoDB, 
    ServicoDB, ProfissionalDB, AgendamentoDB, UsuarioFactory
)

app = FastAPI(title="SAS - Sistema de Agendamento de Serviços", version="1.6.0")

# ==========================================
# INJEÇÃO DE DEPENDÊNCIAS (Segurança e ORM)
# ==========================================

# 1. Controle de Acesso por API-Key (Segurança)
API_KEY_HEADER = APIKeyHeader(name="X-API-KEY", auto_error=True)
CHAVE_SECRETA = "pl2311"

def verificar_api_key(api_key: str = Security(API_KEY_HEADER)):
    if api_key != CHAVE_SECRETA:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Acesso Negado: API-Key inválida.")
    return api_key

# 2. Provedor de Sessão do Banco de Dados (Padrão Singleton)
def get_db():
    db = DatabaseSingleton().SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Todas as rotas abaixo exigem a autenticação via X-API-KEY no Header das requisições
PROTECTED = [Depends(verificar_api_key)]

# ═══════════════════ USUÁRIOS ═══════════════════

@app.post("/usuarios", response_model=Usuario, status_code=201, dependencies=PROTECTED)
def criar_usuario(dados: UsuarioEntrada, db: Session = Depends(get_db)):
    # Usa a Factory para instanciar a classe de banco e aplicar o Hash Bcrypt na senha
    novo_usuario_db = UsuarioFactory.criar_usuario_db(dados)
    try:
        db.add(novo_usuario_db)
        db.commit()
        db.refresh(novo_usuario_db)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="E-mail ou CPF já cadastrado.")
    return novo_usuario_db

@app.get("/usuarios", response_model=List[Usuario], dependencies=PROTECTED)
def listar_usuarios(db: Session = Depends(get_db)):
    return db.query(UsuarioDB).all()

@app.delete("/usuarios/{id}/desativar", status_code=204, dependencies=PROTECTED)
def desativar_usuario(id: str, db: Session = Depends(get_db)):
    usuario = db.query(UsuarioDB).filter(UsuarioDB.id == id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Utilizador não encontrado.")
    
    # Regra de Negócio PP02: Soft Delete (Altera ativo para 0 em vez de apagar)
    usuario.ativo = 0
    db.commit()

# ═══════════════════ SERVIÇOS ═══════════════════

@app.post("/servicos", response_model=Servico, dependencies=PROTECTED)
def criar_servico(dados: ServicoEntrada, db: Session = Depends(get_db)):
    novo_servico = ServicoDB(**dados.model_dump())
    try:
        db.add(novo_servico)
        db.commit()
        db.refresh(novo_servico)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Erro de integridade: Verifique se o estabelecimento existe.")
    return novo_servico

@app.get("/servicos", response_model=List[Servico], dependencies=PROTECTED)
def listar_servicos(db: Session = Depends(get_db)):
    return db.query(ServicoDB).all()

# ═══════════════════ PROFISSIONAIS ═══════════════════

@app.post("/profissionais", response_model=Profissional, dependencies=PROTECTED)
def vincular_profissional(dados: ProfissionalEntrada, db: Session = Depends(get_db)):
    usuario = db.query(UsuarioDB).filter(UsuarioDB.id == dados.usuario_id).first()
    
    # Regra de Negócio PP04: Validação estrita do Cargo
    if not usuario or usuario.cargo != "PROFISSIONAL":
        raise HTTPException(status_code=400, detail="Usuário não encontrado ou não possui o cargo de PROFISSIONAL.")
        
    # Regra de Negócio PP03: Impedir vínculo de usuários inativos
    if usuario.ativo == 0:
        raise HTTPException(status_code=400, detail="Não é possível vincular um profissional desativado.")

    novo_profissional = ProfissionalDB(id=str(uuid.uuid4()), ativo=1, **dados.model_dump())
    db.add(novo_profissional)
    db.commit()
    db.refresh(novo_profissional)
    return novo_profissional

# ═══════════════════ AGENDAMENTOS ═══════════════════

@app.post("/agendamentos", response_model=Agendamento, dependencies=PROTECTED)
def criar_agendamento(dados: AgendamentoEntrada, db: Session = Depends(get_db)):
    servico = db.query(ServicoDB).filter(ServicoDB.id == dados.servico_id).first()
    if not servico:
        raise HTTPException(status_code=404, detail="Serviço não encontrado.")
        
    cliente = db.query(UsuarioDB).filter(UsuarioDB.id == dados.cliente_id).first()
    # Regra de Negócio PP03: Bloqueio de Inativos
    if not cliente or cliente.ativo == 0:
        raise HTTPException(status_code=400, detail="Cliente inexistente ou inativo no sistema.")

    # Cálculo do horário de término do atendimento
    data_fim = dados.data_hora_inicio + timedelta(minutes=servico.duracao_minutos)
    inicio_str = dados.data_hora_inicio.isoformat()
    fim_str = data_fim.isoformat()

    # Regra de Negócio PP06: Unicidade de Agenda (Evita duplicidade no mesmo intervalo)
    concorrente = db.query(AgendamentoDB).filter(
        AgendamentoDB.cliente_id == dados.cliente_id,
        AgendamentoDB.status == "CONFIRMADO",
        AgendamentoDB.data_hora_inicio < fim_str,
        AgendamentoDB.data_hora_fim > inicio_str
    ).first()
    
    if concorrente:
        raise HTTPException(status_code=400, detail="O cliente já possui um agendamento confirmado neste horário.")

    codigo_comprovante = f"SAG-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4].upper()}"
    
    novo_agendamento = AgendamentoDB(
        id=str(uuid.uuid4()),
        cliente_id=dados.cliente_id,
        profissional_id=dados.profissional_id,
        servico_id=dados.servico_id,
        estabelecimento_id=dados.estabelecimento_id,
        data_hora_inicio=inicio_str,
        data_hora_fim=fim_str,
        status="CONFIRMADO",
        observacoes=dados.observacoes,
        comprovante_codigo=codigo_comprovante
    )
    
    db.add(novo_agendamento)
    db.commit()
    db.refresh(novo_agendamento)
    return novo_agendamento

@app.patch("/agendamentos/{id}/cancelar", dependencies=PROTECTED)
def cancelar_agendamento(id: str, db: Session = Depends(get_db)):
    agendamento = db.query(AgendamentoDB).filter(AgendamentoDB.id == id).first()
    if not agendamento:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado.")
        
    data_inicio = datetime.fromisoformat(agendamento.data_hora_inicio)
    
    # Regra de Negócio PP01 / Requisito PL004: Bloqueia cancelamento com menos de 2h de antecedência
    if data_inicio < (datetime.now() + timedelta(hours=2)):
        raise HTTPException(status_code=422, detail="Cancelamento não permitido com menos de 2h de antecedência.")
        
    agendamento.status = 'CANCELADO'
    db.commit()
    return {"mensagem": "Agendamento cancelado com sucesso"}

@app.get("/agendamentos", response_model=List[Agendamento], dependencies=PROTECTED)
def listar_todos_agendamentos(db: Session = Depends(get_db)):
    return db.query(AgendamentoDB).all()    