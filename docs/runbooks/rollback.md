# Runbook: откат изменений и пересчёт данных

Документ отвечает на три вопроса задания D:

1. как откатить плохой SQL;
2. как пересчитать данные за день;
3. кого оповещать.

Все команды выполняются из корня репозитория. Пароль PostgreSQL берётся из
переменных окружения (`.env` в Dev, секреты - в CI/Prod).

## Когда включать rollback

Запускайте откат, если после merge или загрузки:

- `dbt run` или `dbt test` падают на `main`;
- `raw_quality_check.py` возвращает код 1;
- в данных видны дубли, отрицательные суммы возвратов или пустые `order_id`;
- `stg_orders` читает не тот батч, и цифры в отчётах расходятся с ожидаемыми.

Правило: сначала остановить распространение ошибки, потом чинить причину.

## 1. Откат плохого SQL или модели

### Штатный путь (через PR)

1. Найдите коммит, который сломал модель:

   ```powershell
   git log --oneline -- dbt/models
   ```

2. Сделайте revert в отдельной ветке:

   ```powershell
   git checkout main
   git pull
   git checkout -b hotfix/rollback-<кратко>
   git revert <sha>
   git push -u origin hotfix/rollback-<кратко>
   ```

3. Откройте PR в `main`. CI должен стать зелёным: `python-checks` и
   `dbt-checks` (parse, compile, run, test).
4. После merge проверьте, что `main` снова собирается:

   ```powershell
   dbt run  --project-dir dbt --profiles-dir dbt
   dbt test --project-dir dbt --profiles-dir dbt
   ```

### Аварийный путь (Prod недоступен)

Если ждать PR нельзя, откат выполняется на месте, но результат всё равно
фиксируется в Git:

1. На сервере переключитесь на последний известный хороший тег/коммит:

   ```powershell
   git fetch --all
   git checkout <good-sha>
   ```

2. Пересоберите модели:

   ```powershell
   dbt run  --project-dir dbt --profiles-dir dbt
   dbt test --project-dir dbt --profiles-dir dbt
   ```

3. Сразу создайте hotfix-ветку с этим состоянием и проведите её через PR,
   чтобы `main` не разошёлся с Prod.

Не редактируйте файлы прямо на сервере «навсегда»: любое исправление должно
попасть в репозиторий.

## 2. Откат плохого батча данных

Слой RAW идемпотентен: у каждой загрузки есть `batch_id`, а загрузчики
сначала удаляют строки этого батча и только потом вставляют новые.

### Плохой снимок ops (`ops_YYYY-MM-DD`)

`stg_orders` берёт **последний** снимок:

```sql
WHERE batch_id = (SELECT MAX(batch_id) FROM raw.raw_orders)
```

Поэтому плохой батч с максимальным `batch_id` нельзя просто «переждать»:
он будет попадать в STAGING, пока существует.

Вариант A - удалить плохой батч и вернуться к предыдущему:

```powershell
psql -h localhost -U dataops -d shop -c "DELETE FROM raw.raw_orders    WHERE batch_id = 'ops_2026-12-07';"
psql -h localhost -U dataops -d shop -c "DELETE FROM raw.raw_customers WHERE batch_id = 'ops_2026-12-07';"
```

После удаления `MAX(batch_id)` укажет на предыдущий хороший снимок.

Вариант B - перезалить тот же батч исправленным источником:

```powershell
python ingestion/load_ops_snapshot.py --batch-id ops_2026-12-07
```

Загрузчик сам удалит старую версию батча перед вставкой.

### Плохие возвраты (`returns_YYYY-MM-DD`)

```powershell
psql -h localhost -U dataops -d shop -c "DELETE FROM raw.raw_returns WHERE batch_id = 'returns_2017-04-02';"
python ingestion/load_returns.py --date 2017-04-02
```

### Плохие товары (`inventory_YYYY-MM-DD`)

```powershell
psql -h localhost -U dataops -d shop -c "DELETE FROM raw.raw_inventory WHERE batch_id = 'inventory_2026-12-07';"
python ingestion/load_inventory.py --batch-id inventory_2026-12-07
```

После любой операции с RAW обязательно пересоберите STAGING и прогоните
проверки (раздел 3).

## 3. Пересчёт витрин после исправления заказов

Витрины строятся целиком. Исправление одного дня в RAW попадёт в отчёт, только если его содержит выбранный снимок. Модели `stg_orders` и `stg_customers` выбирают максимальный `batch_id` каждая в своей таблице.

1. Проверьте, что загружены нужные снимки и даты партий заказов и клиентов совпадают.

   ```powershell
   docker compose exec -T postgres psql -U dataops -d shop -c "SELECT MAX(batch_id) AS orders_batch FROM raw.raw_orders; SELECT MAX(batch_id) AS customers_batch FROM raw.raw_customers;"
   ```

2. Из корня проекта пересоберите модели и проверьте данные. Команда `dbt run` обновит представления STAGING, таблицу `core.fact_orders` и три витрины MART.

   ```powershell
   dbt run --project-dir dbt --profiles-dir dbt
   dbt test --project-dir dbt --profiles-dir dbt
   ```

3. Сверьте число заказов, число уникальных ключей и сумму дневных показателей. Все три числа должны совпасть. Дополнительно сравните данные исправленного дня с источником.

   ```powershell
   docker compose exec -T postgres psql -U dataops -d shop -c "SELECT COUNT(*) AS orders, COUNT(DISTINCT order_id) AS unique_orders, (SELECT SUM(orders_count) FROM mart.mart_sales_daily) AS mart_orders FROM core.fact_orders;"
   ```

## 4. Проверка после отката

Минимальный чек-лист:

- [ ] `python scripts/raw_quality_check.py` завершился с кодом 0;
- [ ] `dbt run` завершился без ошибок;
- [ ] `dbt test` - все тесты PASS;
- [ ] в `staging.stg_orders` столько строк, сколько ожидается (200 для sample);
- [ ] нет дублей `order_id`;
- [ ] показатели исправленного дня совпадают с проверенными данными за эту же дату.

Если хотя бы один пункт не выполнен, откат не завершён.

## 5. Кого оповещать

| Кого | Когда | Как |
|---|---|---|
| Data engineer / on-call | сразу при обнаружении инцидента | GitHub issue с меткой `incident`, Telegram-чат команды |
| Аналитики и потребители данных | если цифры в отчётах уже разошлись | сообщение в рабочий чат: что сломано, какие данные затронуты, ETA |
| Владелец продукта | если инцидент длится больше 30 минут | краткий статус и план |

Шаблон сообщения:

```text
Инцидент: <краткое описание>
Время: <когда начался и когда обнаружен>
Затронуто: <окружение, модели, батчи, даты>
Причина: <известна / выясняется>
Действия: <откат / перезалив / hotfix>
Статус: <в работе / исправлено / проверено>
ETA: <оценка>
```

После восстановления:

1. закройте issue с описанием причины и исправления;
2. добавьте тест, который поймал бы эту ошибку (pytest или dbt test);
3. обновите этот runbook, если шагов не хватило.

## 6. Ответственные

- Автор pipeline и dbt-моделей: студент (владелец репозитория).
- Проверяющий: преподаватель / ревьюер PR.
- Потребители данных: аналитики, которые используют STAGING и будущие MART.

В учебном проекте роль on-call выполняет автор; в реальном проекте
назначается дежурный и резервный инженер.
