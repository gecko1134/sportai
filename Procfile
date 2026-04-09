web: uvicorn main:app --host 0.0.0.0 --port $PORT --workers 4
worker: python -m celery -A core.celery worker --loglevel=info
