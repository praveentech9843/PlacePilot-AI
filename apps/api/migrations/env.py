from alembic import context
from app import assessment_models, bank_models, diagnosis_models, mentor_models, preparation_models
from app.database import Settings, database_engine
from app.models import Base

metadata = Base.metadata
assert bank_models.Question.metadata is metadata
assert assessment_models.Attempt.metadata is metadata
assert diagnosis_models.Finding.metadata is metadata
assert preparation_models.Plan.metadata is metadata
assert mentor_models.Conversation.metadata is metadata

if context.is_offline_mode():
    context.configure(dialect_name="postgresql", target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    target = context.get_x_argument(as_dictionary=True).get("target", "dev")
    if target not in {"dev", "test", "pilot"} or Settings().pilot != (target == "pilot"):
        raise ValueError("Migration target must match the configured mode")
    engine = database_engine(test=target == "test")
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
