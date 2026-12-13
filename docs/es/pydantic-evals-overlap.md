# Por qué subió el promedio si los casos comparables no cambiaron

**Reproducción breve para quienes evalúan modelos con Pydantic Evals.** Dos corridas pueden puntuar tres de cuatro casos cada una y compartir solo dos. Si el juez falla en un caso distinto en cada corrida, los promedios generales mezclan las puntuaciones con los diferentes casos que llegaron a medirse.

Este ejemplo reproduce el [script de cuatro casos](../../examples/pydantic_overlap.py) de Eval Coverage Check. Usa un evaluador local y tiempos de espera sintéticos: no llama a un modelo, no necesita una clave de API y no mide la calidad de un juez.

## Ejecutar el ejemplo

Necesitas Git, [uv](https://docs.astral.sh/uv/) y Python 3.12 o posterior. Desde el directorio donde quieras clonar el repositorio:

```sh
git clone https://github.com/hermes-labs-ai/eval-coverage-check.git
cd eval-coverage-check
uv run --no-project examples/pydantic_overlap.py
```

El comando instala en un entorno aislado Pydantic Evals 2.81.0 y Eval Coverage Check 0.3.0. La ejecución verificada imprime:

```json
{
  "before_mean": 0.3333333333333333,
  "after_mean": 0.6666666666666666,
  "planned": 4,
  "before_scored": 3,
  "after_scored": 3,
  "paired": 2,
  "before_only": 1,
  "after_only": 1,
  "neither": 0,
  "paired_changed": 0,
  "paired_before_mean": 0.5,
  "paired_after_mean": 0.5
}
```

## Seguir cada caso

El plan fija cuatro casos (`a`, `b`, `c`, `d`). El juez sintético falla en `d` antes y en `a` después; en los demás devuelve una puntuación fija:

| Caso | Antes | Después | En ambas corridas | Cambio comparable |
| --- | ---: | ---: | :---: | --- |
| a | 0 | Sin puntuación | No | No comparable |
| b | 0 | 0 | Sí | Igual |
| c | 1 | 1 | Sí | Igual |
| d | Sin puntuación | 1 | No | No comparable |

El promedio de `a`, `b` y `c` antes es 0,333. El promedio de `b`, `c` y `d` después es 0,667. Pero `b` y `c` son los únicos casos puntuados en ambas corridas, y sus valores no cambian: la media sobre ese mismo par queda en 0,5 antes y después.

**La distinción clave:** cada corrida puntuó 3 de 4 casos; el conjunto emparejado solo contiene 2 de 4. Este resultado no es un ejemplo de tres casos comparables. La diferencia entre los promedios globales refleja que entraron casos distintos en cada cálculo, no un cambio en las puntuaciones de los dos casos comunes.

## Límites de la lectura

- La media emparejada describe solo el solapamiento observado. Aquí hay dos casos comunes; no permite generalizar a otros casos ni concluir que el sistema no cambió donde faltan resultados.
- El ejemplo cuenta cambios exactos y no calcula significación estadística. Es un caso de prueba determinista para verificar el cálculo y el registro de casos sin puntuación. Para evaluar un modelo hacen falta datos y un protocolo adecuados.
- En una evaluación propia, guarda la lista de IDs previstos **antes** de ejecutar. Si la reconstruyes a partir de los resultados, los casos ausentes desaparecen del denominador. Comprueba también que cada ID siga identificando la misma entrada y que el evaluador aplique el mismo criterio en ambas ejecuciones.
- Un timeout, un error de tarea o una puntuación ausente no equivalen a cero. Conserva esos estados y aplica aparte la política de calidad de tu evaluación.

Consulta la sección original [Which cases did both Pydantic Evals runs score?](../../README.md#which-cases-did-both-pydantic-evals-runs-score) para ver el contexto completo. Eval Coverage Check informa qué se puntuó y cuál fue el solapamiento; no decide si una regresión debe bloquear una publicación ni sustituye el análisis del evaluador.
