.PHONY: help install install-whisperx run test lint fmt fmt-check up down logs

help:
	@echo "install          - поставить пакет с dev-зависимостями"
	@echo "install-whisperx - доустановить WhisperX (torch, сотни МБ)"
	@echo "run              - запустить FastAPI локально (reload)"
	@echo "test             - прогнать тесты с покрытием"
	@echo "lint             - ruff проверка app/ и tests/"
	@echo "fmt              - отформатировать (black + ruff --fix)"
	@echo "fmt-check        - проверить форматирование без правок"
	@echo "up / down        - docker compose поднять / погасить"

install:
	pip install -e ".[dev]"

install-whisperx:
	pip install -e ".[whisperx]"

run:
	uvicorn app.main:app --reload

test:
	pytest

lint:
	ruff check app tests

fmt:
	black app tests
	ruff check --fix app tests

fmt-check:
	black --check app tests
	ruff check app tests

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f fastapi
