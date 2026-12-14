REGISTER = {
    "svyatogor": {
        "summary": "Святогор Берестов",
        "value": {
            "username": "svyatogor",
            "password": "Taiga-River-47",
            "first_name": "Святогор",
            "last_name": "Берестов",
            "birth_date": "1998-05-17",
        },
    },
    "svyatopolk": {
        "summary": "Святополк Златоустов",
        "value": {
            "username": "svyatopolk",
            "password": "Taiga-River-47",
            "first_name": "Святополк",
            "last_name": "Златоустов",
            "birth_date": "2001-09-24",
        },
    },
    "vladlen": {
        "summary": "Владлен Снегирёв",
        "value": {
            "username": "vladlen",
            "password": "Taiga-River-47",
            "first_name": "Владлен",
            "last_name": "Снегирёв",
            "birth_date": "1995-02-11",
        },
    },
}

LOGIN = {
    "svyatogor": {
        "summary": "Святогор Берестов",
        "value": {"username": "svyatogor", "password": "Taiga-River-47"},
    },
    "svyatopolk": {
        "summary": "Святополк Златоустов",
        "value": {"username": "svyatopolk", "password": "Taiga-River-47"},
    },
    "vladlen": {
        "summary": "Владлен Снегирёв",
        "value": {"username": "vladlen", "password": "Taiga-River-47"},
    },
}

REFRESH = {
    "refresh": {
        "summary": "Токен из ответа на вход",
        "value": {"refresh_token": "<refresh_token из ответа /auth/login>"},
    }
}

CHANGE = {
    "change": {
        "summary": "Смена пароля",
        "value": {
            "current_password": "Taiga-River-47",
            "new_password": "Sunrise-Trail-82",
        },
    }
}

PUBLISH = {
    "run": {
        "summary": "Первая пробежка",
        "value": {
            "title": "Первая пробежка",
            "content": "Сегодня пробежал пять километров и очень этому рад!",
            "category_id": 2,
        },
    }
}

EDIT = {
    "title": {
        "summary": "Изменить только заголовок",
        "value": {"title": "Мои первые пять километров"},
    }
}

COMMENT = {
    "route": {
        "summary": "Вопрос о маршруте",
        "value": {
            "content": "Святогор, ты бежал по набережной или через парк?"
        },
    }
}

CHANGE_COMMENT = {
    "route": {
        "summary": "Уточнить вопрос",
        "value": {"content": "Святогор, откуда ты стартовал на набережной?"},
    }
}
