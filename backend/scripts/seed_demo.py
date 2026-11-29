import json

from sqlalchemy import func, select

from migrations.bootstrap import bootstrap
from src.config.database import Session
from src.constants.workflow import Role
from src.domain.fixtures import demo_actual_rows, demo_rows
from src.domain.project_info import PROJECT
from src.models.account import Account
from src.models.dataset import Dataset
from src.models.drying import DryingActualSet
from src.services.catalog import add_dataset
from src.services.drying import add_actuals
from src.utils.security import hash_password

ACTUALS_NAME = 'yangyang-drying-actuals-demo'


def seed():
    with Session.begin() as session:
        owner = None
        for role in Role:
            email = f'{role.value}@demo.local'
            account = session.scalar(select(Account).where(Account.email == email))
            if account is None:
                account = Account(email=email, role=role, password_hash=hash_password('Demo-2611!'))
                session.add(account)
                session.flush()
            if role == Role.ADMIN:
                owner = account.id
        name = PROJECT['dataset_name']
        dataset = session.scalar(select(Dataset).where(Dataset.name == name))
        if not dataset:
            dataset = add_dataset(session, name, demo_rows(), owner)
        actuals = session.scalar(select(DryingActualSet).where(DryingActualSet.name == ACTUALS_NAME))
        if not actuals:
            actuals = add_actuals(session, ACTUALS_NAME, demo_actual_rows(), owner)
        return {'accounts': session.scalar(select(func.count()).select_from(Account)),
                'datasets': session.scalar(select(func.count()).select_from(Dataset)),
                'actual_sets': session.scalar(select(func.count()).select_from(DryingActualSet)),
                'demo_rows': len(dataset.rows), 'actual_rows': len(actuals.rows),
                'checksum': dataset.checksum}


if __name__ == '__main__':
    bootstrap()
    print(json.dumps(seed(), ensure_ascii=False))
