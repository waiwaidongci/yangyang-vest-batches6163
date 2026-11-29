import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select

from src.constants.workflow import ModelStatus
from src.domain.drying import OLD_VERSION, DryingActual, decide_version, fit_candidate, parse_actuals
from src.domain.spec import ACTUAL_COLUMNS
from src.models.drying import DryingActualSet, DryingModel
from src.services.audit import record, utc_stamp
from src.utils.csv_files import read_rows


def actuals_info(actual_set):
    return {'id': actual_set.id, 'name': actual_set.name, 'checksum': actual_set.checksum,
            'count': len(actual_set.rows), 'skipped': actual_set.skipped}


def list_actuals(session):
    statement = select(DryingActualSet).order_by(DryingActualSet.id.desc()).limit(100)
    return [actuals_info(actual_set) for actual_set in session.scalars(statement)]


def get_actuals(session, actuals_id):
    actual_set = session.get(DryingActualSet, actuals_id)
    if actual_set is None:
        raise LookupError('找不到实测台账')
    return actual_set


def add_actuals(session, name, raw_rows, owner):
    recorded, skipped = parse_actuals(raw_rows)
    cells = [{
        'batch_id': actual.batch_id,
        'rack_bank': actual.rack_bank,
        'wave_no': actual.wave_no,
        'reading_ratio': actual.reading_ratio,
        'estimated_dry_min': actual.estimated_dry_min,
        'actual_dry_min': actual.actual_dry_min,
        'holdout': actual.holdout,
    } for actual in recorded]
    encoded = json.dumps(cells, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()
    actual_set = DryingActualSet(name=name, rows=cells, skipped=skipped,
                                 checksum=hashlib.sha256(encoded).hexdigest(), created_by=owner)
    session.add(actual_set)
    session.flush()
    return actual_set


def import_actuals(session, payload, owner):
    actual_set = add_actuals(session, payload.name, read_rows(payload.csv, ACTUAL_COLUMNS), owner)
    record(session, 'drying_actuals.imported', actual_set.id, owner)
    session.commit()
    return actuals_info(actual_set)


def model_info(model):
    return {'id': model.id, 'label': model.label, 'version': f'dm-{model.id}', 'status': model.status,
            'actuals_id': model.actuals_id, 'passes_error_gate': model.evaluation['passes_error_gate'],
            'created_at': model.created_at, 'decided_at': model.decided_at}


def list_models(session):
    statement = select(DryingModel).order_by(DryingModel.id.desc()).limit(100)
    return [model_info(model) for model in session.scalars(statement)]


def get_model(session, model_id):
    model = session.get(DryingModel, model_id)
    if model is None:
        raise LookupError('找不到估时模型')
    return model


def model_detail(session, model_id):
    model = get_model(session, model_id)
    return {**model_info(model), 'coefficients': model.coefficients, 'evaluation': model.evaluation}


def fit_model(session, payload, actor):
    actual_set = get_actuals(session, payload.actuals_id)
    evaluation = fit_candidate([DryingActual(**cell) for cell in actual_set.rows])
    model = DryingModel(label=payload.label, actuals_id=actual_set.id, status=ModelStatus.PENDING,
                        coefficients=evaluation['coefficients'], evaluation=evaluation,
                        created_by=actor.id, created_at=utc_stamp(), decided_by=None, decided_at=None)
    session.add(model)
    session.flush()
    record(session, 'drying_model.fitted', model.id, actor.id)
    session.commit()
    return model_info(model)


def signoff(session, model_id, actor):
    model = session.scalar(select(DryingModel).where(DryingModel.id == model_id).with_for_update())
    if model is None:
        raise LookupError('找不到估时模型')
    if model.status != ModelStatus.PENDING:
        raise HTTPException(409, '仅待签核的候选模型可签核')
    if not model.evaluation['passes_error_gate']:
        raise HTTPException(409, '候选模型未在每套读数比下降低全馆总绝对误差，不能签核')
    current = session.scalar(select(DryingModel).where(DryingModel.status == ModelStatus.ACTIVE).with_for_update())
    if current is not None:
        current.status = ModelStatus.SUPERSEDED
    model.status = ModelStatus.ACTIVE
    model.decided_by = actor.id
    model.decided_at = utc_stamp()
    record(session, 'drying_model.signed_off', model.id, actor.id)
    session.commit()
    return model_info(model)


def snapshot_for_order(session, rows):
    """Pin the version and rack-bank judgment at order time; runs keep it across restarts."""
    banks = sorted({row['rack_bank'] for row in rows})
    model = session.scalar(select(DryingModel).where(DryingModel.status == ModelStatus.ACTIVE))
    decision, reasons = decide_version(model.evaluation if model else None, banks)
    adopt = model is not None and decision == 'new'
    return {
        'decision': decision,
        'version': f'dm-{model.id}' if adopt else OLD_VERSION,
        'model_id': model.id if adopt else None,
        'coefficients': model.coefficients if adopt else None,
        'active_model_id': model.id if model else None,
        'active_model_label': model.label if model else None,
        'reasons': reasons,
        'judged_at': utc_stamp(),
    }
