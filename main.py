# main.py
import uuid
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from database import DatabaseSingleton, UsuarioFactory, UsuarioDB, EstabelecimentoDB, ServicoDB, ProfissionalDB, AgendamentoDB
from models import UsuarioSchema, EstabelecimentoSchema, ServicoSchema, ProfissionalSchema, AgendamentoSchema
from security import verificar_api_key

app = FastAPI(title="Sistema de Agendamento")

def get_db():
    db = DatabaseSingleton().SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- ROTAS PÚBLICAS (Qualquer um acessa sem API-KEY) ---

@app.post("/usuarios", status_code=201)
def criar_usuario(dados: UsuarioSchema, db: Session = Depends(get_db)):
    if db.query(UsuarioDB).filter(UsuarioDB.email == dados.email).first():
        raise HTTPException(status_code=400, detail="E-mail já cadastrado.")
    
    novo_usuario = UsuarioFactory.criar_usuario_db(dados)
    db.add(novo_usuario)
    db.commit()
    db.refresh(novo_usuario)
    return {"id": novo_usuario.id, "nome": novo_usuario.nome, "email": novo_usuario.email}

@app.get("/usuarios")
def listar_usuarios(db: Session = Depends(get_db)):
    return db.query(UsuarioDB).filter(UsuarioDB.ativo == 1).all()



@app.post("/agendamentos", status_code=201)
def criar_agendamento(dados: AgendamentoSchema, db: Session = Depends(get_db)):
    cliente = db.query(UsuarioDB).filter(UsuarioDB.id == dados.cliente_id, UsuarioDB.ativo == 1).first()
    if not cliente:
        raise HTTPException(status_code=400, detail="Cliente inválido ou desativado.")
        
    servico = db.query(ServicoDB).filter(ServicoDB.id == dados.servico_id).first()
    if not servico:
        raise HTTPException(status_code=400, detail="Serviço não encontrado.")

    try:
        inicio = datetime.strptime(dados.data_hora_inicio, "%Y-%m-%d %H:%M")
    except ValueError:
        raise HTTPException(status_code=400, detail="Formato de data inválido. Use AAAA-MM-DD HH:MM")
        
    fim = inicio + timedelta(minutes=servico.duracao_minutos)
    str_fim = fim.strftime("%Y-%m-%d %H:%M")

    conflito = db.query(AgendamentoDB).filter(
        AgendamentoDB.profissional_id == dados.profissional_id,
        AgendamentoDB.status == "CONFIRMADO",
        AgendamentoDB.data_hora_inicio < str_fim,
        AgendamentoDB.data_hora_fim > dados.data_hora_inicio
    ).first()
    
    if conflito:
        raise HTTPException(status_code=400, detail="Horário indisponível para este profissional.")

    comprovante = f"COMP-{uuid.uuid4().hex[:8].upper()}"

    novo_agendamento = AgendamentoDB(
        cliente_id=dados.cliente_id,
        profissional_id=dados.profissional_id,
        servico_id=dados.servico_id,
        estabelecimento_id=dados.estabelecimento_id,
        data_hora_inicio=dados.data_hora_inicio,
        data_hora_fim=str_fim,
        status="CONFIRMADO",
        observacoes=dados.observacoes,
        comprovante_codigo=comprovante
    )
    db.add(novo_agendamento)
    db.commit()
    db.refresh(novo_agendamento)
    return novo_agendamento

@app.patch("/agendamentos/{id}/cancelar")
def cancelar_agendamento(id: str, db: Session = Depends(get_db)):
    agendamento = db.query(AgendamentoDB).filter(AgendamentoDB.id == id).first()
    if not agendamento:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado.")
        
    horario_agendamento = datetime.strptime(agendamento.data_hora_inicio, "%Y-%m-%d %H:%M")
    if datetime.now() + timedelta(hours=2) > horario_agendamento:
        raise HTTPException(status_code=400, detail="Cancelamento permitido apenas com 2h de antecedência.")

    agendamento.status = "CANCELADO"
    db.commit()
    return {"message": "Agendamento cancelado com sucesso."}


# --- ROTAS PROTEGIDAS (Exigem X-API-KEY no Header) ---

@app.patch("/usuarios/{id}/desativar", dependencies=[Depends(verificar_api_key)])
def desativar_usuario(id: str, db: Session = Depends(get_db)):
    usuario = db.query(UsuarioDB).filter(UsuarioDB.id == id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    usuario.ativo = 0
    db.commit()
    return {"message": "Usuário desativado com sucesso."}

@app.post("/servicos", status_code=201, dependencies=[Depends(verificar_api_key)])
def criar_servico(dados: ServicoSchema, db: Session = Depends(get_db)):
    novo_servico = ServicoDB(
        nome=dados.nome,
        descricao=dados.descricao,
        preco=dados.preco,
        duracao_minutos=dados.duracao_minutos,
        estabelecimento_id=dados.estabelecimento_id
    )
    db.add(novo_servico)
    db.commit()
    db.refresh(novo_servico)
    return novo_servico

@app.post("/profissionais", status_code=201, dependencies=[Depends(verificar_api_key)])
def criar_profissional(dados: ProfissionalSchema, db: Session = Depends(get_db)):
    novo_prof = ProfissionalDB(
        usuario_id=dados.usuario_id,
        estabelecimento_id=dados.estabelecimento_id,
        especialidade=dados.especialidade
    )
    db.add(novo_prof)
    db.commit()
    db.refresh(novo_prof)
    return novo_prof

@app.delete("/servicos/{id}", status_code=204, dependencies=[Depends(verificar_api_key)])
def deletar_servico(id: str, db: Session = Depends(get_db)):
    servico = db.query(ServicoDB).filter(ServicoDB.id == id).first()
    if not servico:
        raise HTTPException(status_code=404, detail="Serviço não encontrado.")
    
    agendamento_ativo = db.query(AgendamentoDB).filter(
        AgendamentoDB.servico_id == id, 
        AgendamentoDB.status == "CONFIRMADO"
    ).first()
    
    if agendamento_ativo:
        raise HTTPException(
            status_code=400, 
            detail="Não é possível deletar um serviço que possui agendamentos confirmados."
        )

    db.delete(servico)
    db.commit()
    return None

@app.post("/estabelecimentos", status_code=201, dependencies=[Depends(verificar_api_key)])
def criar_estabelecimento(dados: EstabelecimentoSchema, db: Session = Depends(get_db)):
    admin = db.query(UsuarioDB).filter(UsuarioDB.id == dados.administrador_id, UsuarioDB.ativo == 1).first()
    if not admin:
        raise HTTPException(status_code=400, detail="Administrador inválido ou inativo.")
        
    novo_est = EstabelecimentoDB(
        nome=dados.nome,
        descricao=dados.descricao,
        endereco=dados.endereco,
        administrador_id=dados.administrador_id
    )
    db.add(novo_est)
    db.commit()
    db.refresh(novo_est)
    return novo_est