# Asistente de Talleres Meseta: chat para preguntar al RAG del proyecto.
#
# Para ejecutarlo (desde la carpeta del proyecto, con el entorno activado):
#     streamlit run app.py
#
# Usa la misma búsqueda con re-ranking y los mismos modelos que el cuaderno 05. El prompt
# es el del cuaderno 05 con una línea más, para detectar las preguntas fuera de tema.
# Necesita la base chroma_db que crea el cuaderno 02 y la clave GROQ_API_KEY (en local,
# en el archivo .env; nunca escrita en el código).
#
# Cómo funciona Streamlit: cada vez que el usuario toca algo en la página,
# Streamlit vuelve a ejecutar este archivo entero, de arriba abajo. Por eso:
#   - Los modelos se cargan dentro de una función con st.cache_resource,
#     que los guarda en memoria para no volver a cargarlos en cada ejecución.
#   - La conversación se guarda en st.session_state, que es la "memoria"
#     de la página entre una ejecución y la siguiente.
#   - El historial de preguntas ya respondidas se guarda en un archivo,
#     historial.json, para que dure aunque se cierre la página.

import os
import sys
import time
import json
import difflib
import unicodedata
from datetime import datetime
from dotenv import load_dotenv

# Solo hace falta en la nube. Chroma necesita un sqlite moderno y algunos servidores Linux
# traen uno antiguo. Allí se instala el paquete pysqlite3 (ver requirements.txt) y con estas
# líneas se usa en lugar del sqlite del sistema. En el Mac ese paquete no está instalado,
# el import falla y no se cambia nada. Tiene que ir antes de "import chromadb".
try:
    import pysqlite3
    sys.modules['sqlite3'] = pysqlite3
except ImportError:
    pass

import chromadb
import numpy as np
import streamlit as st
from sentence_transformers import SentenceTransformer, CrossEncoder
from groq import Groq


# ---------- Configuración ----------

st.set_page_config(page_title='Asistente de Talleres Meseta', page_icon='🔧', layout='centered')

carpeta = os.path.dirname(os.path.abspath(__file__))

# La base vectorial la crea el cuaderno 02 en la carpeta chroma_db, que no se sube a GitHub.
# En la nube esa carpeta no existe, así que se usa chroma_db_nube: una copia que sí está
# subida. Si se vuelve a ejecutar el cuaderno 02, hay que copiar otra vez chroma_db
# sobre chroma_db_nube para que la app desplegada tenga la base nueva.
ruta_chroma = os.path.join(carpeta, 'chroma_db')
if not os.path.isdir(ruta_chroma):
    ruta_chroma = os.path.join(carpeta, 'chroma_db_nube')

# Archivo donde se guarda el historial de preguntas. No se sube a GitHub (está en .gitignore).
ruta_historial = os.path.join(carpeta, 'historial.json')

# Nombre que se ve en la página -> nombre del modelo en Groq
modelos = {'gpt-oss-120b': 'openai/gpt-oss-120b',
           'qwen3.8-27b': 'qwen/qwen3.8-27b'}

opcion_comparar = 'Comparar los dos'

ejemplos = ['¿Cuánto dura la garantía de una reparación?',
            '¿Qué estaciones ITV hay en la provincia de Valladolid?',
            '¿Cómo sé si mi coche tiene una llamada a revisión?']

# Preguntas fuera de tema: el prompt le pide al modelo que conteste solo con la palabra
# FUERA_DE_TEMA cuando la pregunta no trata de vehículos, ITV, tráfico o el taller.
# Si el modelo la devuelve, la app la cambia por este mensaje, que redirige al usuario.
# Es una instrucción en el prompt, y no la nota del re-ranker, porque el re-ranker solo
# sabe si un trozo responde a la pregunta: a una pregunta del tema que no está en los
# documentos le pone una nota igual de baja que a una de fútbol, y no las distingue.
marca_fuera_de_tema = 'FUERA_DE_TEMA'

mensaje_fuera_de_tema = ('Este asistente solo responde dudas sobre ITV, normativa de tráfico y el taller. '
                         'Prueba, por ejemplo, con «' + ejemplos[0] + '» o con «' + ejemplos[1] + '».')

prompt_sistema = '''Eres el asistente de un taller de vehículos en España.
Responde en español, de forma breve y clara, usando SOLO la información del contexto.
Indica al final la fuente o fuentes que has usado (el nombre del archivo).
Si la pregunta no tiene nada que ver con vehículos, la ITV, el tráfico o el taller, responde solo con la palabra FUERA_DE_TEMA, sin nada más.
Si la pregunta sí trata de esos temas pero el contexto no contiene la respuesta, di exactamente: No lo sé con la información disponible.'''


# ---------- Clave de Groq ----------

# En local la clave está en el archivo .env. En Streamlit Cloud no hay .env: la clave se
# guarda en los "secrets" de la app y se lee con st.secrets. Se prueba primero una forma y,
# si no hay clave, la otra. En local st.secrets da error porque no existe ese archivo de
# secrets; por eso va dentro de try / except. La clave nunca se escribe ni se muestra.
load_dotenv(os.path.join(carpeta, '.env'))
clave_groq = os.getenv('GROQ_API_KEY')

if clave_groq is None:
    try:
        clave_groq = st.secrets['GROQ_API_KEY']
    except Exception:
        clave_groq = None

# Al pegar una clave es fácil que se cuelen espacios o comillas de más: se quitan.
if clave_groq is not None:
    clave_groq = str(clave_groq).strip().strip('"').strip("'").strip()

if clave_groq is None or clave_groq == '':
    # Para saber qué falla sin enseñar ningún dato, se cuenta cuántos secrets hay guardados.
    try:
        numero_secrets = len(st.secrets)
    except Exception:
        numero_secrets = 0
    st.error('Falta la clave GROQ_API_KEY. En local va en el archivo .env. En Streamlit Cloud va en '
             'Manage app, Settings, Secrets, en una línea con esta forma: GROQ_API_KEY = "tu-clave". '
             'Secrets guardados ahora mismo: ' + str(numero_secrets) + '. Si son 0, no se han guardado; '
             'si hay alguno, el nombre no es exactamente GROQ_API_KEY.')
    st.stop()

if not os.path.isdir(ruta_chroma):
    st.error('No encuentro la base vectorial. Ejecuta antes los cuadernos 01 y 02.')
    st.stop()


# ---------- Carga de Chroma y de los modelos (una sola vez) ----------

@st.cache_resource(show_spinner='Cargando los documentos y los modelos de búsqueda...')
def cargar_recursos():
    client = chromadb.PersistentClient(path=ruta_chroma)
    collection = client.get_collection('taller')
    model = SentenceTransformer('intfloat/multilingual-e5-small')
    reranker = CrossEncoder('cross-encoder/mmarco-mMiniLMv2-L12-H384-v1')
    return collection, model, reranker


collection, model, reranker = cargar_recursos()

# El cliente de Groq se crea fuera de la función anterior, en cada ejecución. Es muy ligero,
# y así, si se cambia la clave en los secrets, la app usa la nueva sin tener que reiniciarla.
cliente = Groq(api_key=clave_groq, timeout=30, max_retries=1)


# ---------- Funciones del RAG (las mismas del cuaderno 05) ----------

def buscar_basico(pregunta, k=4):
    vector = model.encode('query: ' + pregunta, normalize_embeddings=True).tolist()
    resultados = collection.query(query_embeddings=[vector], n_results=k)
    trozos = resultados['documents'][0]
    fuentes = []
    for metadato in resultados['metadatas'][0]:
        fuentes.append(metadato['fuente'])
    return trozos, fuentes


def buscar_reranking(pregunta, candidatos=20, k=4):
    trozos, fuentes = buscar_basico(pregunta, k=candidatos)
    parejas = []
    for trozo in trozos:
        parejas.append([pregunta, trozo])
    puntuaciones = reranker.predict(parejas, show_progress_bar=False)
    orden = np.argsort(puntuaciones)[::-1]
    mejores_trozos = []
    mejores_fuentes = []
    for i in orden[:k]:
        mejores_trozos.append(trozos[i])
        mejores_fuentes.append(fuentes[i])
    return mejores_trozos, mejores_fuentes


def construir_prompt(pregunta, trozos, fuentes):
    contexto = ''
    for i in range(len(trozos)):
        contexto = contexto + '[' + str(i + 1) + '] Fuente: ' + fuentes[i] + '\n' + trozos[i] + '\n\n'
    prompt = 'Contexto:\n' + contexto + 'Pregunta: ' + pregunta
    return prompt


def generar(modelo, pregunta, trozos, fuentes):
    # Igual que en el cuaderno 05, pero sin la pausa de 15 segundos: en un chat
    # no se puede hacer esperar al usuario. Si Groq corta por el límite gratuito
    # (8.000 tokens por minuto y modelo), se avisa en vez de dar un error.
    # Devuelve también si ha habido un error, para no guardar ese aviso en el historial.
    prompt = construir_prompt(pregunta, trozos, fuentes)
    inicio = time.time()
    hubo_error = False
    try:
        respuesta = cliente.chat.completions.create(
            model=modelo,
            temperature=0.1,
            messages=[{'role': 'system', 'content': prompt_sistema},
                      {'role': 'user', 'content': prompt}])
        texto = respuesta.choices[0].message.content
        # Si el modelo dice que la pregunta no es del tema, se cambia por el mensaje que redirige.
        if marca_fuera_de_tema in texto:
            texto = mensaje_fuera_de_tema
    except Exception as error:
        # Se explica la causa según el tipo de error. Nunca se muestra la clave.
        hubo_error = True
        tipo = type(error).__name__
        if tipo == 'AuthenticationError':
            texto = ('Groq no acepta la clave (AuthenticationError). Revisa que GROQ_API_KEY esté copiada '
                     'entera y sin caracteres de más, y que la clave siga activa en console.groq.com.')
        elif tipo == 'RateLimitError':
            texto = ('Se ha llegado al límite del plan gratuito de Groq (RateLimitError). '
                     'Espera un minuto y vuelve a intentarlo.')
        elif tipo == 'PermissionDeniedError':
            texto = ('Groq ha rechazado la petición (PermissionDeniedError): la clave es válida pero no '
                     'tiene permiso para este modelo o desde este servidor.')
        else:
            texto = ('No he podido conectar con Groq (' + tipo + '). Vuelve a intentarlo dentro de un momento.')
    segundos = time.time() - inicio
    return texto, segundos, hubo_error


# ---------- Historial de preguntas ----------

# Cada pregunta respondida se guarda en historial.json con su respuesta, sus fuentes,
# los trozos usados, el modelo elegido y la fecha. Si llega otra vez la misma pregunta
# (o casi la misma) con el mismo modelo, se devuelve la respuesta guardada y no se
# llama al modelo. El archivo es una lista de diccionarios en formato JSON.

# Lo parecidas que tienen que ser dos preguntas (de 0 a 1) para dar la guardada.
# Se probó con varias parejas: escribir sin tildes, en minúsculas o con una errata da
# 0,99 o 1; cambiar Valladolid por Palencia da 0,88, y "un turismo" por "una moto", 0,91.
# Con 0,95 se acepta lo primero y no lo segundo. Es mejor que se escape alguna pregunta
# casi igual (solo cuesta una llamada al modelo) que devolver la respuesta de otra.
parecido_minimo = 0.95


def cargar_historial():
    if not os.path.exists(ruta_historial):
        return []
    with open(ruta_historial, encoding='utf-8') as archivo:
        return json.load(archivo)


def guardar_en_historial(entrada):
    historial = cargar_historial()
    historial.append(entrada)
    # ensure_ascii=False para que las tildes se guarden tal cual y el archivo se pueda leer.
    with open(ruta_historial, 'w', encoding='utf-8') as archivo:
        json.dump(historial, archivo, ensure_ascii=False, indent=2)


def normalizar(texto):
    # Minúsculas, sin tildes y sin signos: así "¿Cuánto dura...?" y "cuanto dura" son iguales.
    # unicodedata separa cada letra de su tilde (á pasa a ser a + ´) y luego solo se
    # quedan las letras, los números y los espacios.
    texto = unicodedata.normalize('NFD', texto.lower())
    limpio = ''
    for letra in texto:
        if letra.isalnum() or letra == ' ':
            limpio = limpio + letra
    return ' '.join(limpio.split())


def buscar_en_historial(pregunta, modo):
    # Se recorre el historial de la pregunta más reciente a la más antigua.
    # SequenceMatcher, de la librería estándar difflib, compara dos textos letra a letra
    # y devuelve un número de 0 (nada que ver) a 1 (iguales).
    historial = cargar_historial()
    for entrada in reversed(historial):
        if entrada['modo'] == modo:
            parecido = difflib.SequenceMatcher(None, normalizar(pregunta), normalizar(entrada['pregunta'])).ratio()
            if parecido >= parecido_minimo:
                return entrada
    return None


def mensaje_desde_historial(entrada):
    # Convierte una entrada guardada en un mensaje del chat, marcado con la fecha del historial.
    return {'rol': 'assistant', 'respuestas': entrada['respuestas'], 'trozos': entrada['trozos'],
            'fuentes': entrada['fuentes'], 'fuera_de_tema': entrada['fuera_de_tema'],
            'del_historial': entrada['fecha']}


# ---------- Cómo se pinta un mensaje del chat ----------

def mostrar_mensaje(mensaje):
    if mensaje['rol'] == 'user':
        with st.chat_message('user'):
            st.markdown(mensaje['texto'])
    else:
        with st.chat_message('assistant', avatar='🔧'):
            # Si la respuesta viene del historial, se avisa antes de enseñarla.
            if mensaje['del_historial'] != '':
                st.html('<p class="tm-historial">Respuesta guardada en el historial el '
                        + mensaje['del_historial'] + '. No se ha vuelto a llamar al modelo.</p>')
            # Una columna por respuesta: una sola, o dos si se comparan los modelos.
            # En una pantalla estrecha (móvil) Streamlit pone las columnas una debajo de otra.
            columnas = st.columns(len(mensaje['respuestas']))
            for i in range(len(mensaje['respuestas'])):
                respuesta = mensaje['respuestas'][i]
                with columnas[i]:
                    st.caption(respuesta['modelo'] + ' · ' + str(round(respuesta['segundos'], 1)) + ' s')
                    st.markdown(respuesta['texto'])
            # Si la pregunta era de otro tema, las fuentes no pintan nada y no se enseñan.
            if not mensaje['fuera_de_tema']:
                with st.expander('Fuentes y fragmentos usados (' + str(len(mensaje['trozos'])) + ')'):
                    for i in range(len(mensaje['trozos'])):
                        st.markdown('**[' + str(i + 1) + '] ' + mensaje['fuentes'][i] + '**')
                        st.code(mensaje['trozos'][i], language=None, wrap_lines=True)


# ---------- Página ----------

# El diseño: los colores generales y la tipografía están en .streamlit/config.toml y el
# resto (barra lateral, bienvenida, burbujas del chat) en estilo.css, que se carga aquí.
# st.html sirve para escribir un trozo de HTML en la página; las clases "tm-..." son las
# que define estilo.css. Algunos bloques llevan key="...": Streamlit les pone la clase
# "st-key-..." y así estilo.css puede darles un aspecto propio.
with open(os.path.join(carpeta, 'estilo.css'), encoding='utf-8') as archivo:
    st.html('<style>' + archivo.read() + '</style>')

# La conversación se guarda en session_state para que no se pierda en cada ejecución.
if 'mensajes' not in st.session_state:
    st.session_state.mensajes = []

# Barra lateral, como en ChatGPT o Claude: nueva conversación, modelo e historial.
# En el móvil Streamlit la esconde y se abre con el botón de arriba a la izquierda.
entrada_elegida = None

with st.sidebar:
    st.html('''
    <div class="tm-lateral-marca">
        <span class="tm-marca">Talleres Meseta</span>
        <span class="tm-lema">Asistente de documentación</span>
    </div>
    ''')

    if st.button('＋  Nueva conversación', key='nueva', width='stretch'):
        st.session_state.mensajes = []
        st.rerun()

    st.html('<p class="tm-apartado">Modelo</p>')
    modo = st.radio('Modelo', list(modelos.keys()) + [opcion_comparar], label_visibility='collapsed')

    # Las preguntas del historial, de la más reciente a la más antigua (como mucho 20).
    # Al pulsar una se enseña su respuesta guardada, sin llamar al modelo.
    st.html('<p class="tm-apartado">Preguntas ya hechas</p>')
    historial = cargar_historial()
    if len(historial) == 0:
        st.caption('Aquí aparecerán las preguntas que se vayan haciendo.')
    recientes = list(reversed(historial))[:20]
    with st.container(key='historial'):
        for i in range(len(recientes)):
            if st.button(recientes[i]['pregunta'], key='historial_' + str(i), width='stretch'):
                entrada_elegida = recientes[i]

    st.html('''
    <div class="tm-aviso">
        Talleres Meseta es un taller ficticio creado para un Trabajo Fin de Máster. Las respuestas
        las redacta un modelo de lenguaje a partir de documentos del BOE, la DGT, el Ministerio de
        Industria y las preguntas frecuentes del taller: comprueba siempre la fuente.
    </div>
    ''')

# Cabecera fina, para que en el móvil (con la barra lateral escondida) se vea dónde se está.
st.html('<div class="tm-cabecera"><span class="tm-marca">Talleres Meseta</span>'
        '<span class="tm-lema">' + modo + '</span></div>')

pregunta = st.chat_input('Pregunta sobre ITV, normativa de tráfico o el taller')

for mensaje in st.session_state.mensajes:
    mostrar_mensaje(mensaje)

# Con el chat vacío se enseña una bienvenida con preguntas de ejemplo en forma de tarjeta.
# Va dentro de un hueco (st.empty) para poder quitarla en cuanto se hace la primera pregunta.
zona_bienvenida = st.empty()
if len(st.session_state.mensajes) == 0:
    with zona_bienvenida.container():
        st.html('''
        <div class="tm-bienvenida">
            <div class="tm-bienvenida-icono">🔧</div>
            <h1 class="tm-titulo">¿En qué te puedo ayudar?</h1>
            <p class="tm-subtitulo">Pregunta por la ITV, las llamadas a revisión, la normativa de talleres
            o los servicios del taller. Cada respuesta dice de qué documento sale.</p>
            <p class="tm-meta">Cada pregunta se responde por separado: no recuerda las anteriores</p>
        </div>
        ''')
        with st.container(key='ejemplos'):
            columnas = st.columns(len(ejemplos))
            for i in range(len(ejemplos)):
                with columnas[i]:
                    if st.button(ejemplos[i], key='ejemplo_' + str(i), width='stretch'):
                        pregunta = ejemplos[i]

# Caso 1: se ha pulsado una pregunta del historial en la barra lateral.
if entrada_elegida is not None:
    zona_bienvenida.empty()
    mensaje_usuario = {'rol': 'user', 'texto': entrada_elegida['pregunta']}
    mensaje_asistente = mensaje_desde_historial(entrada_elegida)
    st.session_state.mensajes.append(mensaje_usuario)
    st.session_state.mensajes.append(mensaje_asistente)
    mostrar_mensaje(mensaje_usuario)
    mostrar_mensaje(mensaje_asistente)

# Caso 2: se ha escrito una pregunta (o se ha pulsado un ejemplo).
elif pregunta:
    zona_bienvenida.empty()
    mensaje_usuario = {'rol': 'user', 'texto': pregunta}
    st.session_state.mensajes.append(mensaje_usuario)
    mostrar_mensaje(mensaje_usuario)

    # Antes de buscar nada, se mira si esta pregunta ya está en el historial.
    guardada = buscar_en_historial(pregunta, modo)

    if guardada is not None:
        mensaje_asistente = mensaje_desde_historial(guardada)
    else:
        # La búsqueda se hace una sola vez: si se comparan los dos modelos, reciben los mismos trozos.
        with st.spinner('Buscando en los documentos...'):
            trozos, fuentes = buscar_reranking(pregunta)

        if modo == opcion_comparar:
            nombres = list(modelos.keys())
        else:
            nombres = [modo]

        respuestas = []
        algun_error = False
        fuera_de_tema = True
        for nombre in nombres:
            with st.spinner('Respondiendo con ' + nombre + '...'):
                texto, segundos, hubo_error = generar(modelos[nombre], pregunta, trozos, fuentes)
            respuestas.append({'modelo': nombre, 'texto': texto, 'segundos': segundos})
            if hubo_error:
                algun_error = True
            # Solo se considera fuera de tema si todos los modelos lo han dicho.
            if texto != mensaje_fuera_de_tema:
                fuera_de_tema = False

        mensaje_asistente = {'rol': 'assistant', 'respuestas': respuestas, 'trozos': trozos,
                             'fuentes': fuentes, 'fuera_de_tema': fuera_de_tema, 'del_historial': ''}

        # Se guarda en el historial, salvo que Groq haya dado un error: ese aviso no es una respuesta.
        if not algun_error:
            guardar_en_historial({'fecha': datetime.now().strftime('%d/%m/%Y %H:%M'),
                                  'pregunta': pregunta, 'modo': modo, 'respuestas': respuestas,
                                  'fuentes': fuentes, 'trozos': trozos, 'fuera_de_tema': fuera_de_tema})

    st.session_state.mensajes.append(mensaje_asistente)
    mostrar_mensaje(mensaje_asistente)

    # Si era una pregunta nueva, se vuelve a pintar la página para que aparezca en la barra lateral.
    if guardada is None and not algun_error:
        st.rerun()
