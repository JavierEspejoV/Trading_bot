import os
import time
import threading
import requests
from flask import Flask
from google import genai

# ==================== SERVIDOR WEB ====================
app = Flask(__name__)

@app.route('/')
def home():
    return "Trading Bot Activo y Operando 24/7", 200

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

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
        "chat_id": str(TELEGRAM_CHAT_ID),
        "text": mensaje
    }
    try:
        r = requests.post(url, json=payload, timeout=15)
        print(f"Telegram status: {r.status_code}")
    except Exception as e:
        print(f"Error de red enviando a Telegram: {e}")

# ==================== TWELVE DATA (VELAS OHLC) ====================
def obtener_velas_ohlc(symbol, interval="1h", outputsize=24):
    url = f"https://api.twelvedata.com/time_series?symbol={symbol}&interval={interval}&outputsize={outputsize}&apikey={TWELVE_DATA_API_KEY}"
    try:
        res = requests.get(url, timeout=15).json()
        if "values" in res:
            return res["values"]
        else:
            print(f"Aviso Twelve Data ({symbol}): {res.get('message', 'Error desconocido')}")
            return None
    except Exception as e:
        print(f"Error de conexion Twelve Data: {e}")
        return None

# ==================== MOTOR DE ANÁLISIS TÉCNICO ====================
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
    Precio actual (Spot/Cierre reciente): {precio_actual}
    
    Historial de velas H1 recientes (OHLC):
    {historial_texto}

    Instrucciones:
    1. Analiza la estructura de mercado, zonas de soporte/resistencia institucional y rechazos de mecha (liquidez).
    2. Determina si existe una oportunidad técnica clara de entrada con ratio Riesgo:Beneficio >= 1:2.
    3. Si la hay, genera una orden pendiente con este formato exacto:

    PAR: {par}
    JUSTIFICACIÓN: (Máximo 2 líneas resumiendo estructura técnica y acción del precio)
    TIPO: (Buy Limit / Sell Limit / Buy Stop / Sell Stop)
    EP: (Precio de Entrada)
    SL: (Stop Loss)
    TP1: (Take Profit 1)
    TP2: (Take Profit 2)
    RR: (Ratio R:B)

    Si no hay confluencia técnica clara en este momento, responde únicamente con la palabra: ESPERAR
    """

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt
        )
        return response.text
    except Exception as e:
        print(f"Error consultando Gemini: {e}")
        return None

# ==================== BUCLE DE MONITOREO ====================
def bucle_trading():
    time.sleep(5)
    enviar_alerta_telegram("🚀 Trading Bot Conectado\nDatos institucionales de Twelve Data integrados.\nMonitoreo cada 15 min activo.")
    
    while True:
        try:
            print("Iniciando escaneo institucional de Forex...")
            for par in PARES:
                resultado = analizar_mercado(par)
                if resultado and "ESPERAR" not in resultado.upper():
                    enviar_alerta_telegram(resultado)
                time.sleep(2)
            
            # Intervalo de 15 minutos (900 segundos)
            time.sleep(900)
        except Exception as e:
            print(f"Error en ciclo: {e}")
            time.sleep(60)

# ==================== EJECUCIÓN ====================
if __name__ == "__main__":
    hilo = threading.Thread(target=bucle_trading, daemon=True)
    hilo.start()
    run_web()
