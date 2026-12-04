# Search Intent Finder

Aplicación full-stack para análisis automatizado de intención de búsqueda SEO y clustering de keywords.

## Capturas

![Vista 1](docs/shot-1.png)


## Arquitectura

```
code/
├── backend/          # FastAPI + Python
│   ├── main.py       # Entry point
│   ├── config.py     # Configuración (API keys via .env)
│   ├── services/     # Servicios: Serper, Scraper, LLM, Clustering
│   └── routers/      # Endpoints de la API
└── frontend/         # React + Vite + TailwindCSS
    └── src/
        ├── App.tsx
        ├── api.ts
        └── components/
```

## Workflow del Análisis

1. **SERP Analysis** - Busca cada keyword en Google via Serper.dev → Top 10 resultados
2. **Web Scraping** - Scrapea H1, H2s e intro de los top 5 resultados
3. **AI Classification** - LLM analiza el contenido scrapeado y clasifica la intención
4. **Domain Overlap Clustering** - Agrupa keywords con ≥70% de dominios compartidos

## Setup

### Requisitos previos
- Python 3.10+
- Node.js 18+
- API Key de [Serper.dev](https://serper.dev)
- API Key de [Google Gemini](https://aistudio.google.com/apikey)

### Backend

```bash
cd backend

# Crear y activar entorno virtual
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate # Linux/Mac

# Instalar dependencias
pip install -r requirements.txt

# Configurar API keys
# Editar el archivo .env con tus keys:
# SERPER_API_KEY=tu_key
# GEMINI_API_KEY=tu_key

# Ejecutar servidor
python main.py
```

El backend estará en `http://localhost:8000`

### Frontend

```bash
cd frontend

# Instalar dependencias
npm install

# Ejecutar dev server
npm run dev
```

El frontend estará en `http://localhost:5173`

## Uso

1. Abre `http://localhost:5173` en tu navegador
2. Sube un archivo Excel con una columna de keywords
3. Revisa las keywords detectadas
4. Inicia el análisis
5. Espera a que el workflow complete (aprox. 15s por keyword)
6. Descarga el Excel con los resultados agrupados

## Output del Excel

El archivo de resultados incluye:
- **Keyword** - La keyword original
- **Intención Clásica** - Informacional / Navegacional / Transaccional / Comercial
- **Intención Específica** - Comparativa / Opinativa / Exploratoria
- **Verbo de Acción** - Asking / Doing / Expressing
- **Público Objetivo** - B2B / B2C / General
- **Clúster Semántico** - Nombre del grupo temático sugerido
- **Formato de Contenido** - Tipo de contenido recomendado
- **SERP Features** - Features detectadas en la SERP
- **Grupo Overlap** - Grupo de keywords con dominios compartidos ≥70%

## Configuración

Variables de entorno en `backend/.env`:

| Variable | Descripción | Default |
|----------|-------------|---------|
| `SERPER_API_KEY` | API key de Serper.dev | (requerido) |
| `GEMINI_API_KEY` | API key de Google Gemini | (requerido) |
| `GEMINI_MODEL` | Modelo de Gemini | gemini-3.1-flash-lite |
| `SERP_LOCATION` | Ubicación de la búsqueda | Mexico |
| `SERP_LANGUAGE` | Idioma de resultados | es |
| `SERP_COUNTRY` | País de la búsqueda | mx |
| `OVERLAP_THRESHOLD` | Umbral de overlap para clustering | 0.70 |
