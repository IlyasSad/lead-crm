# Lead CRM — Мини-сервис распределения лидов

## Запуск

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Swagger UI: http://localhost:8000/docs

## Модель данных

```
Operator (оператор)
├── id, name, is_active, max_active_leads
└── source_weights[] → связь с источниками

Source (источник/бот)
├── id, name
└── operator_weights[] → связь с операторами

OperatorSourceWeight (вес оператора на источнике)
├── operator_id, source_id, weight

Lead (лид)
├── id, external_id (уникальный идентификатор), name
└── contacts[] → обращения

Contact (обращение)
├── lead_id, source_id, operator_id, is_active, created_at
```

## Алгоритм распределения

**Идентификация лида:** по `external_id` (телефон/email/uid). Если лид с таким ID существует — используется он, иначе создаётся новый.

**Выбор оператора:**
1. Получаем всех операторов, назначенных на источник с их весами
2. Фильтруем: `is_active=true` И `текущая_нагрузка < max_active_leads`
3. Из оставшихся выбираем **weighted random** — вероятность выбора пропорциональна весу

**Нагрузка оператора** = количество активных обращений (`is_active=true`).

**Если подходящих операторов нет:** обращение создаётся с `operator_id=null`. Можно назначить позже вручную.

## API

| Метод | Эндпоинт | Описание |
|-------|----------|----------|
| POST | `/operators` | Создать оператора |
| GET | `/operators` | Список операторов с текущей нагрузкой |
| PATCH | `/operators/{id}` | Изменить активность/лимит |
| POST | `/sources` | Создать источник |
| GET | `/sources` | Список источников с весами операторов |
| POST | `/sources/{id}/operators` | Назначить операторов на источник |
| POST | `/contacts` | Создать обращение (автораспределение) |
| GET | `/contacts` | Список всех обращений |
| PATCH | `/contacts/{id}/close` | Закрыть обращение |
| GET | `/leads` | Список лидов |
| GET | `/leads/{id}/contacts` | Обращения конкретного лида |
| GET | `/stats/distribution` | Статистика по источникам и операторам |

## Пример использования

```bash
# Создать операторов
curl -X POST localhost:8000/operators -H "Content-Type: application/json" -d '{"name":"Анна","max_active_leads":5}'
curl -X POST localhost:8000/operators -H "Content-Type: application/json" -d '{"name":"Борис","max_active_leads":5}'

# Создать источник
curl -X POST localhost:8000/sources -H "Content-Type: application/json" -d '{"name":"telegram_bot"}'

# Назначить операторов (вес 10 и 30 = ~25% и ~75%)
curl -X POST localhost:8000/sources/1/operators -H "Content-Type: application/json" \
  -d '[{"operator_id":1,"weight":10},{"operator_id":2,"weight":30}]'

# Создать обращение
curl -X POST localhost:8000/contacts -H "Content-Type: application/json" \
  -d '{"lead_external_id":"+79001234567","lead_name":"Иван","source_id":1}'
```
