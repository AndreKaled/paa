# Simulador do TNT Run combinatório

Arquivos:

- `tnt_run.py`: jogo, agentes, busca e experimentos, sem dependências externas;
- `test_tnt_run.py`: testes automatizados com `unittest`.

## Comandos

### Exemplo toy e árvore de busca

```bash
python3 tnt_run.py toy
python3 tnt_run.py toy --trace
```

O valor `+1` significa vitória do jogador **da vez na posição avaliada**; `-1`, derrota. A árvore impressa mostra os estados, os movimentos e os retornos da recursão.

### Partida entre agentes

```bash
python3 tnt_run.py play --a search --b greedy --depth 4 --seed 7
python3 tnt_run.py play --a random --b greedy --depth 3
python3 tnt_run.py play --a search --b random --nodes 8 --density 0.3 --depth 4
```

Agentes disponíveis:

- `random`: escolhe um movimento legal uniformemente;
- `greedy`: maximiza a diferença de área alcançável após um turno;
- `search`: escolhe pelo Negamax com alfa-beta e profundidade limitada.

### Comparação exata com e sem poda

```bash
python3 tnt_run.py experiment --max-n 7 --graphs 2 --seed 3
python3 tnt_run.py experiment --max-n 8 --graphs 5 --order --csv resultados.csv
```

Cada linha mostra o tamanho do grafo, o vencedor exato, os estados visitados, as podas e os tempos. `--order` ativa a ordenação de movimentos por área. O CSV pode ser aberto em uma planilha para gerar gráficos.

### Testes

```bash
python3 -m unittest -v test_tnt_run.py
```

## Como modificar

- **Outro exemplo:** altere `toy_game()`, informando vértices, arestas e posições iniciais. Para grafos sem o desenho especial, `render_state()` imprime a lista de adjacências.
- **Outra heurística:** crie uma função com a mesma assinatura de `area_heuristic(game, state)` e passe-a a `search(..., heuristic=sua_funcao)`.
- **Outro agente:** acrescente uma regra em `choose_move()` e seu nome nas opções do comando `play`.
- **Outras instâncias:** use `Game(vertices, edges)` e `game.initial_state(a, b)` diretamente ou altere `random_connected_game()`.

## Relação com a análise de complexidade

`search(..., depth=None)` executa uma DFS completa com backtracking. Não há memoização, tabela de transposição nem armazenamento da árvore: cada chamada guarda apenas o estado e os dados do ramo atual. Como cada movimento remove um bloco, a profundidade é limitada por `|R|`. Isso auxilia a visualizar o algoritmo usado na discussão de pertinência a PSPACE.

`depth=N` ativa a busca heurística e não deve ser usado como evidência do algoritmo exato. `--trace` é apropriado apenas para árvores pequenas, pois produz muita saída, embora não armazene o histórico em memória.

**O script não prova PSPACE-dificuldade.** Redução, gadgets, prova de pertinência e análise formal do espaço continuam sendo etapas matemáticas manuais exigidas pela especificação.
