# TFM Proyecto 2 · Un asistente RAG para un taller

Un asistente que responde preguntas sobre la documentación de un taller de coches en España: normativa de talleres, ITV, llamadas a revisión, estaciones ITV y las preguntas frecuentes del propio taller. Busca la respuesta en documentos de cinco formatos distintos y dice siempre de cuál la ha sacado. Se puede usar desde los cuadernos o desde una página web: [tfm-p2-rag.streamlit.app](https://tfm-p2-rag.streamlit.app/).

> La app se duerme cuando lleva un rato sin visitas. Si al entrar aparece un botón para despertarla, hay que pulsarlo y esperar un par de minutos a que arranque.

## Índice

- [Posibles casos de uso](#posibles-casos-de-uso)
- [Elección del proyecto](#elección-del-proyecto)
- [Los documentos](#los-documentos)
- [Cómo funciona](#cómo-funciona)
- [Cómo ejecutarlo](#cómo-ejecutarlo)
- [Principales complicaciones](#principales-complicaciones)
- [Evolución](#evolución)
  - [El asistente básico](#el-asistente-básico)
  - [El re-ranking](#el-re-ranking)
  - [Otro modelo](#otro-modelo)
  - [Quién califica](#quién-califica)
- [La aplicación](#la-aplicación)
  - [Preguntas fuera de tema](#preguntas-fuera-de-tema)
  - [Historial de preguntas](#historial-de-preguntas)
- [Limitaciones](#limitaciones)
- [Cómo he usado la IA](#cómo-he-usado-la-ia)
- [Puntos de mejora y evolución](#puntos-de-mejora-y-evolución)

## Posibles casos de uso

Si tuviera que explicárselo a un amigo que tiene un taller, empezaría por algo que pasa todos los días: las dudas sobre normativa. Un cliente quiere saber cuánto dura la garantía de la reparación, si le tienen que dar el presupuesto por escrito o cuándo le toca pasar la ITV, y la respuesta está en un real decreto que nadie tiene a mano. Este asistente está pensado para eso: que quien atiende el mostrador, o quien está en el foso, pregunte con sus propias palabras y tenga la respuesta en unos segundos, sin ponerse a buscar entre los PDF del BOE. También le sirve a un conductor que quiera resolver una duda sobre su coche antes de llamar al taller.

Se usa como cualquier chat. Se entra en [tfm-p2-rag.streamlit.app](https://tfm-p2-rag.streamlit.app/), se escribe la pregunta y contesta en pocas líneas, diciendo de qué documento ha sacado la información. Debajo de cada respuesta se pueden abrir los fragmentos exactos que ha leído, así que siempre se puede comprobar. Las preguntas que ya se han hecho quedan guardadas en un lateral, y si alguien repite una, la respuesta sale al momento. Funciona igual desde el móvil.

Lo que más valoro es que está hecho para no inventarse las cosas: solo responde con lo que hay en los documentos. Si la respuesta no está, lo reconoce, y si le preguntas algo que no tiene que ver con el taller, te lo dice y te propone por dónde ir. En la evaluación, con diez preguntas cuya respuesta comprobé contra los documentos, acertó nueve. No es infalible, y por eso enseña siempre la fuente, pero como primera consulta rápida antes de ir al texto oficial ahorra tiempo.

A alguien que quisiera invertir en ello le diría que lo valioso no son estos documentos, sino la idea. Hoy trabaja con normativa pública del BOE, la DGT y el Ministerio de Industria y con las preguntas frecuentes de un taller inventado, y todo con herramientas gratuitas. La misma idea vale para la documentación propia de cualquier taller, como sus tarifas, sus procedimientos o sus manuales: basta con cambiar los documentos y volver a crear la base de búsqueda. Va en la línea del primer proyecto del máster, el [tasador de coches de ocasión](https://tasador-coches-ocasion.streamlit.app/): una herramienta sencilla, que se usa desde el navegador, para un problema concreto del mundo del coche.

## Elección del proyecto

Trabajo en un taller de coches y me gusta la mecánica. La idea que me rondaba era reunir la información técnica del taller en un sitio al que cualquier mecánico pudiera preguntar: una guía rápida y ágil, tenga la experiencia que tenga quien la consulta.

Con la documentación de mi trabajo no pude hacerlo. Esa información es cautiva de la marca y no es fácil acceder a ella para montar un sistema así. Busqué entonces lo más parecido que fuera público: la normativa de talleres y de ITV del BOE, la página de la DGT sobre llamadas a revisión y el registro de estaciones ITV del Ministerio de Industria. Añadí unas preguntas frecuentes de un taller inventado para el proyecto, Talleres Meseta, con horarios, precios y servicios que no existen.

Elegí hacer un RAG porque me parecía interesante justo para eso. Un modelo de lenguaje no sabe nada de mis documentos, así que primero se buscan los trozos que hablan de la pregunta y después se le pide que responda solo con ellos.

## Los documentos

Están todos en data/raw/. Son siete, en cinco formatos, y al trocearlos salen 850 trozos.

| Archivo | Formato | Fuente | Trozos |
|---|---|---|---|
| rd_1457_1986_talleres_reparacion.pdf | PDF | [BOE · Real Decreto 1457/1986](https://www.boe.es/buscar/act.php?id=BOE-A-1986-18896) | 76 |
| dudas_anexo_ix_reglamento_vehiculos.pdf | PDF | [Ministerio de Industria y Turismo · ITV](https://industria.gob.es/Calidad-Industrial/vehiculos/Paginas/inspeccion-tecnica-vehiculos.aspx) | 51 |
| rd_920_2017_inspeccion_tecnica_vehiculos.html | HTML | [BOE · Real Decreto 920/2017](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12841) | 287 |
| dgt_llamadas_a_revision.html | HTML | [DGT · Llamadas a revisión](https://www.dgt.es/muevete-con-seguridad/vehiculos-seguros/llamadas-a-revision/) | 10 |
| rd_920_2017_inspeccion_tecnica_vehiculos.xml | XML | [BOE · Real Decreto 920/2017 (XML)](https://www.boe.es/diario_boe/xml.php?id=BOE-A-2017-12841) | 275 |
| registro_estaciones_itv_2026.csv | CSV | [Ministerio de Industria y Turismo · Registro de estaciones ITV 2026](https://industria.gob.es/Calidad-Industrial/vehiculos/Paginas/inspeccion-tecnica-vehiculos.aspx), convertido de XLSX a CSV | 143 |
| faq_taller.md | Markdown | Elaboración propia (Talleres Meseta, ficticio) | 8 |

El Real Decreto 920/2017 está dos veces, en HTML y en XML. Lo dejé así para cubrir los dos formatos, sabiendo que 562 de los 850 trozos son contenido repetido.

## Cómo funciona

```mermaid
flowchart TD
    A[Documentos en data/raw<br>PDF, HTML, XML, CSV, Markdown] --> B[Ingesta: texto plano + fuente]
    B --> C[Trozos de 800 caracteres, solape 100]
    C --> D[Embeddings: multilingual-e5-small]
    D --> E[(Chroma: 850 trozos)]
    Q[Pregunta] --> F{Búsqueda}
    E --> F
    F -->|Básica| G[Los 4 trozos más parecidos]
    F -->|Re-ranking| H[20 candidatos, el cross-encoder deja 4]
    G --> I[Prompt: instrucciones + trozos con su fuente + pregunta]
    H --> I
    I --> J[Modelo de lenguaje en Groq:<br>gpt-oss-120b o qwen3.8-27b]
    J --> K[Respuesta con sus fuentes]
```

Cada formato se lee a su manera (cuaderno 01). Los PDF, con pypdf. El HTML y el XML, con BeautifulSoup, quitando menús, scripts y estilos. El CSV, con pandas, convirtiendo cada fila en una frase del tipo "La estación ITV 411 de VEIASA está en...", porque el buscador entiende mejor frases que columnas sueltas. El Markdown se lee tal cual.

Todo ese texto se parte en trozos de 800 caracteres con 100 de solape. Es el método más simple, y en 800 caracteres cabe un párrafo o una pregunta entera de la FAQ. Cada trozo se convierte en un vector y se guarda en Chroma (cuaderno 02).

Cuando llega una pregunta, se convierte también en vector y Chroma devuelve los trozos más parecidos. Esos trozos, numerados y con su fuente, van dentro del mensaje que recibe el modelo de lenguaje. Al modelo le pido dos cosas: que cite la fuente y que, si el contexto no tiene la respuesta, diga "No lo sé con la información disponible". En un taller, una respuesta inventada sobre una garantía es peor que reconocer que no se sabe.

El modelo de lenguaje es gpt-oss-120b, servido por Groq con su plan gratuito, a temperatura 0,1 para que improvise poco.

## Cómo ejecutarlo

Está probado con Python 3.14.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Hacen falta dos claves gratuitas. Se copia el archivo .env.example con el nombre .env y se pegan detrás del signo igual. El archivo .env no se sube a GitHub.

- GROQ_API_KEY, de [console.groq.com](https://console.groq.com). La usan los cuadernos 03, 04 y 05 y la app.
- GEMINI_API_KEY, de [aistudio.google.com](https://aistudio.google.com). Solo la usa el cuaderno 05, para los jueces.

Los cuadernos se ejecutan en orden, del 01 al 05, con el kernel del .venv. El 01 crea data/processed/chunks.csv y el 02 crea chroma_db/, que necesitan los siguientes. El 04 tarda unos 11 minutos y el 05 unos 10, por las pausas. Se entregan ya ejecutados, con sus salidas, para poder leerlos sin lanzarlos.

La app se arranca así y se abre sola en el navegador:

```
streamlit run app.py
```

Funciona nada más clonar el repositorio, sin ejecutar antes los cuadernos, porque si no encuentra chroma_db usa la copia de chroma_db_nube. Solo necesita la clave de Groq.

Esto es lo que hay en el repositorio:

```
tfm-p2-RAG/
├── data/
│   ├── raw/                  # los 7 documentos originales
│   └── processed/            # chunks.csv (no se sube; lo crea el cuaderno 01)
├── chroma_db/                # base vectorial (no se sube; la crea el cuaderno 02)
├── chroma_db_nube/           # copia de la base para la app desplegada
├── models/                   # vacía (los modelos se descargan de Hugging Face)
├── notebooks/
│   ├── 01_ingesta.ipynb
│   ├── 02_embeddings_chroma.ipynb
│   ├── 03_asistente_basico.ipynb
│   ├── 04_reranking_evaluacion.ipynb
│   └── 05_comparacion_modelos.ipynb
├── outputs/                  # gráficos de los cuadernos 04 y 05
├── app.py                    # la app de chat
├── estilo.css                # diseño de la app
├── .streamlit/config.toml    # colores y tipografía de la app
├── .env.example              # plantilla para las claves
├── requirements.txt
└── README.md
```

## Principales complicaciones

La primera complicación fue arrancar. Un RAG tiene muchas piezas y desde las clases había pasado tiempo, así que antes de escribir código necesité ordenar el proceso completo, desde los documentos hasta la respuesta. Para eso, y para elegir y poner en marcha los embeddings, me ayudó Grok, el asistente de IA de xAI.

Lo que más me costó fueron los embeddings: encontrar un modelo que sirviera y, sobre todo, entender cómo funcionan de verdad.

El primero que valoré, paraphrase-multilingual-MiniLM-L12-v2, solo lee 128 tokens, y habría cortado mis trozos de 800 caracteres sin avisar. Acabé en multilingual-e5-small, que lee hasta 512, es gratuito y pequeño, y entiende español. Tiene una manía: hay que escribir query: delante de las preguntas y passage: delante de los documentos. Antes de seguir comprobé que mi trozo más largo ocupa 360 tokens, así que no se corta ninguno.

Lo que me sorprendió vino después. Una vez que tienes el modelo, usarlo es muy fácil: con unas pocas líneas cada trozo queda convertido en un vector de 384 números y Chroma se encarga de encontrar los parecidos. Las herramientas de IA me ayudaron mucho a entender qué estaba pasando ahí dentro.

Por el camino hubo además unos cuantos tropiezos. Al leer el XML del BOE me salía un solo trozo, porque la búsqueda de la etiqueta texto se metía también en los niveles de dentro, donde están las referencias a otras normas; se arregló pidiéndole que buscara solo en el primer nivel. En la evaluación, Groq empezó a devolver el error 429: el plan gratuito permite 8.000 tokens por minuto y las llamadas seguidas lo superaban, así que puse una pausa de 15 segundos después de cada llamada, y por eso el cuaderno 04 tarda unos 11 minutos. Renombré la carpeta del proyecto y el entorno virtual dejó de funcionar, porque un .venv lleva su ruta escrita dentro y no se puede mover de sitio, así que hubo que crearlo de nuevo. El despliegue tampoco salió a la primera: la app daba un fallo con la clave de Groq y hubo que retocar cómo la lee. Y lo del juez de Google, que cuento más abajo, fue lo que más tiempo se llevó.

## Evolución

### El asistente básico

Lo probé con cinco preguntas (cuaderno 03). Acertó la periodicidad de la ITV, qué hacer con una llamada a revisión y lo del presupuesto por escrito. A una pregunta que no tenía nada que ver, quién ganó el Mundial de 2010, contestó que no lo sabía, que es lo que tiene que hacer.

```
Pregunta: ¿El taller está obligado a darme un presupuesto por escrito antes de reparar el coche?

Sí, el taller está obligado a entregarte un presupuesto por escrito antes de iniciar la reparación. Según el Real Decreto 1457/1986, todo cliente tiene derecho a un presupuesto escrito con una validez mínima de doce días hábiles, y la reparación solo comienza cuando lo firmas o renuncias por escrito a que se haga.

Fuentes: faq_taller.md; rd_1457_1986_talleres_reparacion.pdf
```

Falló en la que mejor conozco, porque soy de allí: las estaciones ITV de Valladolid. Listó seis de las siete. Faltaba la de Peñafiel, y no por culpa del modelo: el trozo donde aparece no estaba entre los cuatro que le llegaron.

### El re-ranking

Como el fallo estaba en la búsqueda, la mejora tenía que ir ahí (cuaderno 04). El modelo e5 convierte la pregunta y los trozos en vectores por separado. Es rápido, pero nunca los lee juntos. Un cross-encoder sí lee la pregunta y el trozo a la vez y les pone una nota, a cambio de ser más lento. Combiné los dos: e5 trae 20 candidatos, el cross-encoder los ordena y me quedo con los 4 mejores. Usé mmarco-mMiniLMv2-L12-H384-v1, que pesa unos 470 MB; la alternativa que miré, bge-reranker-v2-m3, pasa de 2 GB.

Para medirlo preparé 10 preguntas con su respuesta comprobada contra los documentos, y dos medidas: si la búsqueda trae el trozo que contiene el dato, y si la respuesta es correcta según un modelo que hace de juez.

| | Básico | Con re-ranking |
|---|---|---|
| La búsqueda trae el trozo correcto (de 9 preguntas) | 8 | 8 |
| Respuesta correcta según el juez (de 10 preguntas) | 7 | 9 |

![Comparativa básico frente a re-ranking](outputs/comparativa_reranking.png)

Con re-ranking entra el trozo de Peñafiel y la respuesta de Valladolid sale completa. La de Utrera falla en las dos versiones: su trozo no aparece ni entre los 20 candidatos, y el re-ranking solo puede reordenar lo que ya se ha encontrado.

Hay un detalle que conviene contar. De las tres respuestas que el juez dio por malas en la versión básica, una, la del plazo para reparar los defectos leves, dice lo mismo que la de la versión con re-ranking, que sí dio por buena. El juez se contradijo. Contando esa como correcta, el básico acierta 8 de 10 y la mejora real es de una sola pregunta. Con 10 preguntas, una de diferencia no demuestra gran cosa.

### Otro modelo

En la tutoría, mi tutor me preguntó si había probado más modelos. No lo había hecho, así que lo hice (cuaderno 05). Dejé fija la búsqueda con re-ranking y cambié solo el modelo: frente a gpt-oss-120b puse qwen3.8-27b, de otra familia y unas cuatro veces más pequeño. No había mucho donde elegir, porque en el plan gratuito de Groq no hay ningún Llama de chat; solo los ofrecen a cuentas Enterprise.

| | gpt-oss-120b | qwen3.8-27b |
|---|---|---|
| Respuesta correcta (de 10 preguntas) | 9 | 9 |
| Tiempo medio por respuesta | 1,00 s | 0,61 s |
| Tiempo mediano | 0,91 s | 0,38 s |
| Tokens de salida, de media | 245 | 78 |

![Comparativa de los dos modelos](outputs/comparativa_modelos.png)

Empate en acierto. Los dos fallan solo Utrera, que vuelve a ser un fallo de la búsqueda y no del modelo. El pequeño es más rápido porque escribe menos: gpt-oss-120b razona antes de contestar y da respuestas más completas, y qwen3.8-27b va al grano. En la app dejé gpt-oss-120b como opción por defecto porque qwen3.8-27b está en fase de pruebas en Groq y pueden retirarlo, pero en estas preguntas el pequeño hace el mismo trabajo.

### Quién califica

Lo que más vueltas dio de esa comparación fue el juez. En el cuaderno 04 calificaba el propio gpt-oss-120b, y aquí era uno de los dos que competían. No me parecía bien que se pusiera nota a sí mismo, así que busqué otro, con la condición de que fuera gratuito.

Estuve valorando Jev, de TypeSafe, un modelo que no escribe texto: recibe una pregunta cerrada y devuelve la probabilidad de que la respuesta sea sí. Su API no es gratuita, así que no me servía. Probé entonces con el modelo gratuito más capaz de Google, Gemini 4 Hydrogen, y el cuaderno se quedaba colgado sin dar ningún error. Costó dar con el motivo: el plan gratuito solo permite 20 peticiones al día, justo las que gasta una evaluación, y la librería de Google reintenta los errores por su cuenta sin avisar.

Al final califican dos jueces. El principal es Gemini 3.5 Flash-Lite, con el mismo criterio que en el cuaderno 04. El segundo es Gemini Decision 1, un modelo del mismo tipo que Jev que Google publicó el 11 de noviembre de 2026 y que sí tiene nivel gratuito. Coincidieron en las 20 respuestas.

## La aplicación

Con el asistente funcionando en los cuadernos, quise llevarlo un paso más allá: una página web donde cualquiera pueda hacerle preguntas sin abrir un cuaderno. Está hecha con Streamlit, en app.py.

Deja elegir el modelo. Debajo de cada respuesta enseña los fragmentos que se han usado y de qué documento sale cada uno. Y tiene un modo que lanza la misma pregunta a los dos modelos y pone las respuestas una al lado de la otra, con lo que ha tardado cada uno. Está pensada también para el móvil, donde las respuestas salen una debajo de otra.

Elegí Streamlit frente a Gradio porque se despliega gratis desde el propio repositorio de GitHub y porque es la herramienta habitual para paneles de datos, así que me sirve para más cosas.

Está desplegada en Streamlit Community Cloud desde la rama main, en [tfm-p2-rag.streamlit.app](https://tfm-p2-rag.streamlit.app/). Si lleva un rato sin visitas aparece dormida: hay que pulsar el botón que sale y esperar un par de minutos. La clave de Groq no está en el repositorio: va en los secrets del servicio. Como la base vectorial no se sube a GitHub, la app desplegada usa una copia guardada en chroma_db_nube.

Después de la segunda tutoría le cambié el aspecto para que se pareciera más a un chatbot como ChatGPT o Claude. Ahora tiene una barra lateral con el botón de nueva conversación, el modelo y las preguntas ya hechas; al entrar recibe con una pantalla de bienvenida y tres preguntas de ejemplo en forma de tarjeta, y las preguntas salen en burbuja a la derecha y las respuestas a la izquierda. Mantuve los colores azul y ámbar del taller. En el móvil la barra lateral se esconde detrás de un botón para dejar sitio al chat.

En esa misma tutoría, mi tutor me propuso dos mejoras: que la app reconociera las preguntas que no son del tema y que guardara un historial de las preguntas ya respondidas.

### Preguntas fuera de tema

Antes, si alguien preguntaba quién ganó el Mundial de 2010, la app contestaba que no lo sabía con la información disponible. Es correcto, pero no ayuda: parece que el asistente ha fallado, cuando en realidad la pregunta no era para él. Ahora contesta que solo responde dudas sobre ITV, normativa de tráfico y el taller, y propone dos preguntas de ejemplo. Una pregunta del tema que no está en los documentos, como qué aceite lleva un Ford Focus, sigue recibiendo el "No lo sé".

Lo primero que miré fue la nota del re-ranker, porque ya la tenía calculada. No sirve. El cross-encoder sabe si un trozo responde a la pregunta, pero no si la pregunta es del tema. A las preguntas que sí están en los documentos les pone notas positivas, de 1,7 a 9,9. Pero a las del tema que no están les pone entre −5,7 y −2,0, y a las de fuera de tema, entre −6,8 y −2,4: las dos se mezclan y no hay un corte que las separe.

Así que lo resolví con una línea más en el prompt: si la pregunta no tiene nada que ver con vehículos, la ITV, el tráfico o el taller, el modelo debe contestar solo con la palabra FUERA_DE_TEMA. Cuando la app la recibe, la cambia por el mensaje que redirige al usuario. Lo probé con quince preguntas, cinco de cada tipo, y los dos modelos:

| Tipo de pregunta | Ejemplos | gpt-oss-120b | qwen3.8-27b |
|---|---|---|---|
| Del tema y en los documentos | garantía de una reparación, ITV de un turismo, estaciones de Valladolid | responde las 5 | responde las 5 |
| Del tema pero no en los documentos | aceite de un Ford Focus, velocidad máxima en autopista, correa de distribución | "No lo sé" en las 5 | "No lo sé" en las 5 |
| Fuera de tema | Mundial de 2010, receta de tortilla, el tiempo de mañana en Valladolid | redirige las 5 | redirige las 5 |

Acertaron las treinta. Me gustó que el tiempo de mañana en Valladolid lo detectaran como fuera de tema aunque nombre una ciudad que aparece en los documentos.

### Historial de preguntas

Cada pregunta que se responde se guarda en un archivo, historial.json, con la respuesta, las fuentes, los fragmentos usados, el modelo elegido y la fecha. Si llega otra vez la misma pregunta, o casi la misma, con el mismo modelo, la app devuelve la respuesta guardada sin llamar al modelo y lo avisa con una etiqueta: "Respuesta guardada en el historial el...". Ahorra tiempo y cuota de Groq. Las preguntas guardadas aparecen en la barra lateral, y al pulsar una se ve su respuesta. Los avisos de error de Groq no se guardan, porque no son respuestas.

Lo delicado era decidir cuándo dos preguntas son "casi iguales". Primero probé con los embeddings de e5, pero dan una similitud muy alta a preguntas que piden cosas distintas: las estaciones ITV de Valladolid y las de Palencia sacan 0,93, casi lo mismo que la misma pregunta escrita sin tildes. Habría devuelto la respuesta de otra provincia. Al final comparo el texto: paso las dos preguntas a minúsculas, les quito las tildes y los signos, y las comparo letra a letra con SequenceMatcher, de la librería estándar difflib, que da un número de 0 a 1. Escribir sin tildes o con una errata da 0,99 o 1; cambiar Valladolid por Palencia da 0,88, y "un turismo" por "una moto", 0,91. Puse el corte en 0,95. Prefiero que alguna pregunta casi igual se escape, que solo cuesta una llamada al modelo, a dar la respuesta de otra.

El archivo no se sube a GitHub (está en el .gitignore).

## Limitaciones

La pregunta de Utrera no la acierta ninguna versión. Al trocear el CSV por caracteres, cada trozo mezcla varias estaciones y la que busco se diluye entre las demás.

El modelo no contesta exactamente igual cada vez, aunque la temperatura sea baja, y la lista de 20 candidatos de la búsqueda también cambia un poco de una ejecución a otra.

Los jueces son modelos y se equivocan, como se vio en el cuaderno 04. Por eso los cuadernos enseñan todas las respuestas, para poder revisarlas a mano.

Parte de estas limitaciones vienen de haber usado solo modelos gratuitos. gpt-oss-120b y qwen3.8-27b cumplen, pero hay modelos más potentes que darían mejores resultados, y esos son de pago. Para un trabajo de máster no procedía pagar por ellos, y Gemini 4 Hydrogen solo lo pude probar con las 20 peticiones al día que deja gratis. En un despliegue real para una empresa sí pondría un modelo más potente como base. No haría falta irse a uno de frontera: me plantearía uno ligero, rápido y barato, como el propio Gemini 4 Hydrogen o GPT Luna.

La app desplegada es pública y gasta la cuota gratuita de mi clave de Groq, y se duerme cuando lleva horas sin visitas. Su base vectorial es una copia hecha a mano: si se vuelve a ejecutar el cuaderno 02, hay que rehacerla.

El historial no dura en la app desplegada. Streamlit Community Cloud borra los archivos que escribe la app cada vez que se reinicia o se duerme, así que historial.json se pierde y vuelve a empezar vacío. En local sí se conserva. Además, el historial es uno solo para todos los que usan la app: cualquiera ve en la barra lateral las preguntas que han hecho los demás. En un uso real, el historial iría a una base de datos, que no se borra al reiniciar y permitiría separarlo por usuario.

La detección de preguntas fuera de tema depende de lo que decida el modelo. En las quince pruebas acertó siempre, pero una pregunta en el límite, como el precio de la gasolina, la puede clasificar de una forma o de otra.

## Cómo he usado la IA

He usado un asistente de IA durante todo el proyecto. Me ha servido para llevar el guion del trabajo, para escribir código y para ayudarme a decidir. Las decisiones las he tomado yo, y a partir de ellas la he ido guiando. Fue cosa mía, por ejemplo, no dejar que un modelo se calificara a sí mismo y buscar otro juez, o desplegar la app desde la rama main y no desde la de trabajo.

Hasta que no tenía algo claro y bien explicado, no lo daba por bueno. Esas explicaciones están en los propios cuadernos.

También me ayudó a buscar qué modelos gratuitos podía usar. Y me ha gustado poder llevar el proyecto un paso más allá gracias a ella, con la pequeña página web para hacer preguntas y comparar los modelos.

## Puntos de mejora y evolución

Si empezara de cero lo haría parecido. Lo que cambiaría está en la búsqueda, que es donde se pierden las respuestas: trocear el CSV con una estación por trozo en lugar de por caracteres, quitar el duplicado del Real Decreto 920/2017 y preparar más preguntas de evaluación, para que las diferencias sean de fiar.

Lo que de verdad me gustaría es usarlo con la información técnica de un taller, para que cualquier mecánico tenga esa guía rápida. Hoy no puedo, porque esa información es cautiva de la marca.
