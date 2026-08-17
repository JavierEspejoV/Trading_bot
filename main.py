import os
import time
import threading
import requests
from flask import Flask
from google import genai

# ==================== CONFIGURACIÓN ====================
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TWELVE_DATA_API_KEY = os.getenv("TWELVE_DATA_API_KEY")

PARES = ["EUR/USD", "USD/JPY", "EUR/GBP"]

client = genai.Client(api_key=GEMINI_API_KEY)

# ==================== TELEGRAM ====================
def enviar_alerta_telegram(mensaje):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": str(TELEGRAM_CHAT_ID).strip(),
        "text": mensaje
    }
    try:
        r = requests.post(url, json=payload, timeout=15)
        print(f"--> ESTADO TELEGRAM: {r.status_code} | Respuesta: {r.text}")
    except Exception as e:
        print(f"--> ERROR DE RED TELEGRAM: {e}")

# ==================== TWELVE DATA ====================
def obtener_velas_ohlc(symbol, interval="1h", outputsize=24):
    url = f"https://api.twelvedata.com/time_series?symbol={symbol}&interval={interval}&outputsize={outputsize}&apikey={TWELVE_DATA_API_KEY}"
    try:
        res = requests.get(url, timeout=15).json()
        if "values" in res:
            return res["values"]
        else:
            print(f"Aviso Twelve Data ({symbol}): {res.get('message', 'Sin datos')}")
            return None
    except Exception as e:
        print(f"Error Twelve Data: {e}")
        return None

# ==================== ANÁLISIS TÉCNICO ====================
def analizar_mercado(par):
    velas_1h = obtener_velas_ohlc(par, interval="1h", outputsize=24)
    if not velas_1h:
        return None

    historial_texto = "Fecha/Hora | Apertura | Máximo | Mínimo | Cierre\n"
    for v in reversed(velas_1h[:12]):
        historial_texto += f"{v['datetime']} | O: {v['open']} | H: {v['high']} | L: {v['low']} | C: {v['close']}\n"

    precio_actual = velas_1h[0]['close']

    prompt = f"""
    Eres un analista cuantitativo e institucional senior de Forex para Swing Trading.
    Par analizado: {par}
    Precio actual: {precio_actual}
    
    Historial de velas H1 recientes (OHLC):
    {historial_texto}

    Instrucciones:
    1. Analiza estructura técnica institucional, soportes/resistencias y rechazos de mecha.
    2. Si existe oportunidad con ratio R:B >= 1:2, genera la orden con este formato:
    PAR: {par}
    JUSTIFICACIÓN: (Máximo 2 líneas)
    TIPO: (Buy Limit / Sell Limit / Buy Stop / Sell Stop)
    EP: (Precio Entrada)
    SL: (Stop Loss)
    TP1: (Take Profit 1)
    TP2: (Take Profit 2)
    RR: (Ratio R:B)

    Si no hay confluencia clara, responde únicamente con la palabra: ESPERAR
    """

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt
        )
        return response.text
    except Exception as e:
        print(f"Error Gemini: {e}")
        return None

# ==================== BUCLE EN SEGUNDO PLANO ====================
def bucle_trading():
    time.sleep(10)
    while True:
        try:
            print("--- Iniciando ciclo de escaneo Forex ---")
            for par in PARES:
                res = analizar_mercado(par)
                if res and "ESPERAR" not in res.upper():
                    enviar_alerta_telegram(res)
                time.sleep(2)
            time.sleep(900)  # 15 minutos
        except Exception as e:
            print(f"Error en bucle: {e}")
            time.sleep(60)

# ==================== SERVIDOR WEB ====================
app = Flask(__name__)

@app.route('/')
def home():
    return "Trading Bot Activo y Operando 24/7", 200

if __name__ == "__main__":
    # 1. Enviar mensaje de prueba directo antes de levantar el servidor
    print("--> Enviando mensaje inicial de arranque...")
    enviar_alerta_telegram("🚀 Trading Bot Conectado\nDatos institucionales de Twelve Data integrados.\nMonitoreo activo cada 15 min.")
    
    # 2. Iniciar el hilo de escaneo recurrente
    hilo = threading.Thread(target=bucle_trading, daemon=True)
    hilo.start()
    
    # 3. Iniciar el servidor web de Render
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
