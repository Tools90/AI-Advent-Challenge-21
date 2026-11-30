# Проверка retrieval

Один и тот же запрос к двум индексам. Показаны топ-3 результата.

## Как оркестратор маршрутизирует вызовы между MCP-серверами?

### fixed

- `0.515` · code/day20/main.go · func buildMCPServerConfigs(exe, workDir string, cfg config) []MCPServerConfig {
  - string(os.PathListSeparator)+os.Getenv("PATH")) 		} 		configs = append(configs, MCPServerConfig{ 			Name:    "filesystem", 			Command: command, 			Args:    args, 			Env:     env, 			Dir:     workDir, 		}) 	} 	return configs }  func buildSystemPrompt(cfg config, statuses []MCPStatus) string { 	var b 
- `0.507` · code/day20/finance_mcp.go · func runFinanceMCPServer() {
  - on{Name: "finance", Version: "1.0.0"}, nil) 	mcp.AddTool(server, &mcp.Tool{ 		Name:        "calculate_trip_budget", 		Description: "Считает общий бюджет поездки в рублях по дням и дневному лимиту", 	}, calculateTripBudgetTool) 	mcp.AddTool(server, &mcp.Tool{ 		Name:        "convert_currency", 		Desc
- `0.506` · code/day20/mcp.go · func (m *MCPManager) AddTools(tools map[string]Tool) {
  - nil { 			continue 		}  		serverTools := append([]*mcp.Tool{}, conn.tools...) 		sort.Slice(serverTools, func(i, j int) bool { return serverTools[i].Name < serverTools[j].Name }) 		for _, mcpTool := range serverTools { 			exposed := uniqueToolName(m.routes, serverName, mcpTool.Name) 			route := mcpRou

### structural

- `0.537` · code/day20/main.go · type server struct {
  - type server struct { 	cfg     config 	store   *ChatStore 	agent   *Agent 	mcp     *MCPManager 	mcpInfo []MCPStatus 	chatMu  sync.Mutex }
- `0.511` · code/day20/mcp.go · type mcpRoute struct {
  - type mcpRoute struct { 	server string 	tool   string 	conn   *mcpConnection }
- `0.491` · code/day20/mcp.go · type MCPManager struct {
  - type MCPManager struct { 	mu           sync.RWMutex 	configs      []MCPServerConfig 	conns        map[string]*mcpConnection 	routes       map[string]mcpRoute 	startTimeout time.Duration }

## Почему агент не должен выдумывать результат при ошибке инструмента?

### fixed

- `0.394` · docs/day16-observability.md · Интерфейс
  - ения, tools, параметры) и ответ (content/tool_calls, usage, finish_reason). Запрос и ответ можно развернуть на весь экран. - Вся работа агента (LLM-вызовы и tool_calls) свёрнута в блок «Работа агента»; по умолчанию он закрыт, финальный ответ виден сразу. - У каждого хода — количество шагов модели, т
- `0.394` · docs/day6-agent-console.md · Интерфейс
  - ения, tools, параметры) и ответ (content/tool_calls, usage, finish_reason). Запрос и ответ можно развернуть на весь экран. - Вся работа агента (LLM-вызовы и tool_calls) свёрнута в блок «Работа агента»; по умолчанию он закрыт, финальный ответ виден сразу. - У каждого хода — количество шагов модели, т
- `0.393` · pdf/rag-2005.11401.pdf · PDF page 10
  -  knowledge source, will probably never be entirely factual and completely devoid of bias. Since RAG can be employed as a language model, similar concerns as for GPT-2 [50] are valid here, although arguably to a lesser extent, including that it might be used to generate abuse, faked or misleading con

### structural

- `0.526` · docs/day16-observability.md · Как работает агент
  - ## Как работает агент  1. Пользователь отправляет сообщение. 2. Агент отправляет историю + схемы инструментов в DeepSeek. 3. Если модель вернула `tool_calls`, агент:    - выполняет каждый инструмент;    - добавляет в историю assistant-сообщение с `tool_calls`;    - добавляет tool-сообщения с результ
- `0.526` · docs/day6-agent-console.md · Как работает агент
  - ## Как работает агент  1. Пользователь отправляет сообщение. 2. Агент отправляет историю + схемы инструментов в DeepSeek. 3. Если модель вернула `tool_calls`, агент:    - выполняет каждый инструмент;    - добавляет в историю assistant-сообщение с `tool_calls`;    - добавляет tool-сообщения с результ
- `0.340` · docs/day16-observability.md · AI Advent Challenge — День 6
  - # AI Advent Challenge — День 6  Agent Console: чат с агентом, который сам вызывает инструменты через tool calling.

## Как рассчитывается бюджет поездки?

### fixed

- `0.415` · docs/day20-orchestration.md · MCP-серверы
  - :  ```text weather__search_weather weather__ping finance__calculate_trip_budget finance__convert_currency finance__ping filesystem__write_file ```  Одинаковые `ping` на weather и finance не конфликтуют: реестр хранит маршрут `имя инструмента → сервер + исходное имя`, поэтому вызов уходит в нужное со
- `0.275` · code/day20/mcp_servers_test.go · Заголовок файла
  - package main  import ( 	"context" 	"path/filepath" 	"strings" 	"testing" )  func TestTripBudgetAndCurrencyFlow(t *testing.T) { 	_, budget, err := calculateTripBudgetTool(context.Background(), nil, BudgetArgs{Days: 3, DailyBudget: 8000}) 	if err != nil { 		t.Fatal(err) 	} 	if budget.TotalRUB != 24000
- `0.259` · docs/day16-observability.md · Как работает агент
  - ита от зацикливания: максимум 6 шагов модели.  ## Инструменты  | Инструмент | Аргументы | Что делает | |---|---|---| | `get_current_time` | `timezone` (IANA, опционально) | Текущие дата/время, по умолчанию UTC | | `calculate` | `expression` | Арифметика: `+ - * /`, скобки, десятичные дроби | | `conv

### structural

- `0.529` · docs/day20-orchestration.md · Сценарий
  - ## Сценарий  ```text Спланируй поездку в Москву на 3 дня с бюджетом 8000 рублей в день. Узнай погоду, посчитай бюджет в рублях и долларах и сохрани отчёт в файл moscow-trip.md в разрешённой папке. ```  Ожидаемая длинная цепочка:  ```text weather__search_weather finance__calculate_trip_budget finance
- `0.333` · code/day20/finance_mcp.go · type BudgetArgs struct {
  - type BudgetArgs struct { 	Days        int     `json:"days" jsonschema:"количество дней поездки"` 	DailyBudget float64 `json:"dailyBudget" jsonschema:"бюджет на один день в рублях"` }
- `0.321` · code/day20/mcp_servers_test.go · func TestTripBudgetAndCurrencyFlow(t *testing.T) {
  - func TestTripBudgetAndCurrencyFlow(t *testing.T) { 	_, budget, err := calculateTripBudgetTool(context.Background(), nil, BudgetArgs{Days: 3, DailyBudget: 8000}) 	if err != nil { 		t.Fatal(err) 	} 	if budget.TotalRUB != 24000 { 		t.Fatalf("budget = %v, want 24000", budget.TotalRUB) 	}  	_, converted,

## Что такое retrieval-augmented generation?

### fixed

- `0.649` · pdf/rag-2005.11401.pdf · PDF page 7
  - G-Sequence’s generations are more diverse than RAG-Token’s, and both are signiﬁcantly more diverse than BART without needing any diversity-promoting decoding. Retrieval Ablations A key feature of RAG is learning to retrieve relevant information for the task. To assess the effectiveness of the retrie
- `0.582` · pdf/rag-2005.11401.pdf · PDF page 9
  - . These approaches have proved successful in a number of domains including Machine Translation [18, 22] and Semantic Parsing [21]. Our approach does have several differences, including less of emphasis on lightly editing a retrieved item, but on aggregating content from several pieces of retrieved c
- `0.562` · pdf/rag-2005.11401.pdf · PDF page 1
  - purpose ﬁne-tuning recipe for retrieval-augmented generation (RAG) — models which combine pre-trained parametric and non-parametric mem- ory for language generation. We introduce RAG models where the parametric memory is a pre-trained seq2seq model and the non-parametric memory is a dense vector ind

### structural

- `0.620` · pdf/rag-2005.11401.pdf · PDF page 9
  - [PDF page 9]  and speciﬁc. We conducted an thorough investigation of the learned retrieval component, validating its effectiveness, and we illustrated how the retrieval index can be hot-swapped to update the model without requiring any retraining. In future work, it may be fruitful to investigate if
- `0.510` · pdf/rag-2005.11401.pdf · PDF page 19
  - [PDF page 19]  In preliminary experiments, we observed that for some tasks such as story generation [11], the retrieval component would “collapse” and learn to retrieve the same documents regardless of the input. In these cases, once retrieval had collapsed, the generator would learn to ignore the d
- `0.423` · pdf/rag-2005.11401.pdf · PDF page 6
  - [PDF page 6]  BART will complete the partial decoding "The Sun Also Rises" is a novel by this author of "A with "The Sun Also Rises" is a novel by this author of "A Farewell to Arms". This example shows how parametric and non-parametric memories work together—the non-parametric component helps to gu
