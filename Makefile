.PHONY: run stop test lint format

run:
	@docker compose run --build --rm --no-deps migrate python -c "from infrastructure.db import config"
	docker compose up --build -d

stop:
	docker compose --profile test down

test:
	docker compose run --build --rm test

lint:
	docker compose run --build --rm --no-deps test sh -ec \
		'ruff check --no-cache . && ruff format --no-cache --check .'

format:
	docker compose run --build --rm --no-deps \
		--user "$$(id -u):$$(id -g)" -v "$(CURDIR):/srv" test sh -ec \
		'ruff check --no-cache --fix-only . && ruff format --no-cache .'
