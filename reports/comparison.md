# Сравнение стратегий chunking

## Коротко

| Показатель | fixed | structural |
|---|---:|---:|
| Чанков | 271 | 268 |
| Чанков с разрывами | 270 | 78 |
| Чанков без контекста | 145 | 10 |

**Главное:** structural даёт на **192** меньше разрывов и на **135** меньше чанков без контекста.

## Как читать отчёт

- **Разрыв** — граница чанка прошла внутри предложения, функции, таблицы или списка.
- **Без контекста** — в чанке нет заголовка, сигнатуры функции, шапки таблицы или контекста страницы PDF.
- **fixed** — фиксированный размер, простая нарезка.
- **structural** — нарезка по заголовкам, функциям и страницам.

## Корпус

- Документов: **19**
- Символов: **138,311**
- Оценка страниц: **76.8**
- PDF-страниц: **19**

## Размеры чанков

| Стратегия | Чанков | Символы: min / медиана / среднее / max | Токены: медиана / max |
|---|---:|---|---:|
| fixed | 271 | 120 / 600 / 584.8 / 601 | 190 / 310 |
| structural | 268 | 11 / 350.0 / 520.3 / 1213 | 122.0 / 493 |

## Разрывы

| Стратегия | Предложения | Функции | Таблицы | Списки | Любой разрыв |
|---|---:|---:|---:|---:|---:|
| fixed | 172 | 98 | 13 | 24 | 270 |
| structural | 61 | 16 | 0 | 1 | 78 |

## Чанки без контекста

| Стратегия | Нет заголовка/страницы | Нет сигнатуры кода | Таблица без шапки | Список без вступления | Всего |
|---|---:|---:|---:|---:|---:|
| fixed | 118 | 22 | 4 | 1 | 145 |
| structural | 0 | 10 | 0 | 0 | 10 |

## Примеры проблемных чанков

### fixed

- `fixed:984eb361d506ff02` · docs/day16-observability.md · раздел: Настройки (.env) · 600 символов
  - Причины: **sentence_break, table_break, list_break, table_without_header**

```text
`DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | Базовый URL API |
| `DEEPSEEK_MODEL` | `deepseek-flash` | Модель |
| `PORT` | `8085` | Порт сервера |

Модель работает с `thinking: disabled` и `temperature: 0`, чтобы tool calling был предсказуемым.

## Интерфейс

- Слева — каталог инструментов со схемами аргументов.
- Кнопки проверочных запросов.
- Справа — чат: сообщение пользователя, карточки `tool_calls` с аргу
```

- `fixed:384dd3e1ba34d700` · docs/day6-agent-console.md · раздел: Настройки (.env) · 600 символов
  - Причины: **sentence_break, table_break, list_break, table_without_header**

```text
`DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | Базовый URL API |
| `DEEPSEEK_MODEL` | `deepseek-flash` | Модель |
| `PORT` | `8085` | Порт сервера |

Модель работает с `thinking: disabled` и `temperature: 0`, чтобы tool calling был предсказуемым.

## Интерфейс

- Слева — каталог инструментов со схемами аргументов.
- Кнопки проверочных запросов.
- Справа — чат: сообщение пользователя, карточки `tool_calls` с аргу
```

- `fixed:6a5f792f53f1c04c` · docs/day8-agents.md · раздел: Инструменты · 600 символов
  - Причины: **sentence_break, table_break, list_break, table_without_header**

```text
рованному курсу |
| `list_documents` | — | Список книг: id, название, автор, символы, ≈ токены |
| `document_stats` | `document_id` | Точные символы, слова, абзацы и строки |
| `search_document` | `document_id`, `query`, `limit` | Число вхождений и фрагменты с контекстом |
| `read_document` | `document_id` | Читает и возвращает весь текст документа сразу |

Текст книги не передаётся в аргументах инструментов — сервер
```

### structural

- `structural:af9a3426f0723f6b` · code/day20/weather_mcp.go · раздел: func currentWeather(ctx context.Context, location geoLocation) (WeatherResult, error) { · 97 символов
  - Причины: **function_break**

```text
func currentWeather(ctx context.Context, location geoLocation) (WeatherResult, error) {

}, nil
}
```

- `structural:9242b57d80741834` · pdf/rag-2005.11401.pdf · раздел: PDF page 3 · 115 символов
  - Причины: **sentence_break**

```text
[PDF page 3]

document should be retrieved. Given a ﬁne-tuning training corpus of input/output pairs (xj, yj), we
3
```

- `structural:e85e06660545172c` · code/day20/mcp.go · раздел: func (m *MCPManager) callRoute(ctx context.Context, exposed string, args map[string]any) (… · 192 символов
  - Причины: **function_break**

```text
func (m *MCPManager) callRoute(ctx context.Context, exposed string, args map[string]any) (any, error) {

texts = append(texts, text.Text)
		}
	}
	return map[string]any{"content": texts}, nil
}
```

## Вывод

- Fixed-size даёт предсказуемый размер, но чаще рвёт предложения, таблицы, списки и функции.
- Structural сохраняет заголовки и сигнатуры, поэтому меньше теряет контекст.
- Обе версии индекса сохранены отдельно и доступны для поиска.
