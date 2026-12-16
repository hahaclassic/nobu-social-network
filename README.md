# Nothing but net

Социальная сеть с короткими записями и автоматическим анализом контента.

- Python, FastAPI, SQLAlchemy, PostgreSQL 18, Redis
- Лента реализована с помощью Push модели (fan-out on write)
- Обновление кеша ленты и анализ публикаций выполняется асинхронно с помощью фоновых воркеров
- Опциональный ИИ-анализ публикаций через GigaChat

## Запуск

Зависимости: Docker, Docker Compose, Make

```sh
git clone https://github.com/hahaclassic/nobu.git
cd nobu
cp .env.example .env
```

- Для `JWT_SECRET` нужно не менее 32 символов.
- Для включения ИИ-анализа необходимо указать Authorization Key
в `GIGACHAT_CREDENTIALS`. 

```sh
make run
```

[Swagger UI](http://127.0.0.1:8000/docs)


## Тесты

```sh
make test
```

## Линтер и форматирование

```sh
make lint
make format
```

## Остановка

```sh
make stop
```
