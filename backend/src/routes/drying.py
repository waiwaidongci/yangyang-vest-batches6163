from fastapi import APIRouter, Query
from fastapi.responses import Response

from src.controllers.dependencies import Actor, Admin, Db, Writer
from src.domain.fixtures import demo_actual_rows
from src.domain.spec import ACTUAL_COLUMNS
from src.schemas.drying import DryingActualImport, DryingActualInfo, DryingModelCreate, DryingModelInfo
from src.services import drying
from src.utils.csv_files import write_rows

router = APIRouter()


@router.get('/drying-actuals', response_model=list[DryingActualInfo])
def actuals(session: Db, actor: Actor):
    return drying.list_actuals(session)


@router.get('/drying-actuals/demo.csv')
def actuals_template(actor: Writer):
    return Response(write_rows(ACTUAL_COLUMNS, demo_actual_rows(), protect_formulas=False),
                    media_type='text/csv',
                    headers={'Content-Disposition': 'attachment; filename="demo-actuals.csv"'})


@router.get('/drying-actuals/{actuals_id}')
def actuals_detail(actuals_id: int, session: Db, actor: Writer,
                   offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    actual_set = drying.get_actuals(session, actuals_id)
    return {**drying.actuals_info(actual_set), 'rows': actual_set.rows[offset:offset + limit]}


@router.post('/drying-actuals', response_model=DryingActualInfo, status_code=201)
def actuals_import(payload: DryingActualImport, session: Db, actor: Writer):
    return drying.import_actuals(session, payload, actor.id)


@router.get('/drying-models', response_model=list[DryingModelInfo])
def models(session: Db, actor: Actor):
    return drying.list_models(session)


@router.post('/drying-models', response_model=DryingModelInfo, status_code=201)
def fit(payload: DryingModelCreate, session: Db, actor: Writer):
    return drying.fit_model(session, payload, actor)


@router.get('/drying-models/{model_id}')
def model_detail(model_id: int, session: Db, actor: Actor):
    return drying.model_detail(session, model_id)


@router.post('/drying-models/{model_id}/signoff', response_model=DryingModelInfo)
def signoff(model_id: int, session: Db, actor: Admin):
    return drying.signoff(session, model_id, actor)
