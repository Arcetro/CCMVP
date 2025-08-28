# AI Agent MVP - Sistema de Agentes Inteligentes

Un sistema de agentes de IA minimalista diseñado para automatizar tareas repetitivas con control estricto de costos.

## 🎯 Características Principales

- **Agente Conversacional** con procesamiento de lenguaje natural
- **Herramientas Integradas**: búsqueda web, lectura de archivos, calculadora
- **Control de Costos en Tiempo Real** con alertas y límites presupuestarios
- **Interfaz Web Simple** construida con Streamlit
- **Analytics Básicos** para monitoreo de uso
- **Seguridad por Diseño** con validación de entradas y sandboxing

## 🚀 Setup Rápido

### Prerrequisitos
- Python 3.8+
- OpenAI API Key
- 2GB RAM, 1GB storage

### Instalación

1. **Clonar repositorio**
```bash
git clone <repository-url>
cd simple-agent-mvp
```

2. **Instalar dependencias**
```bash
pip install -r requirements.txt
```

3. **Configurar variables de entorno**
```bash
cp .env.example .env
# Editar .env con tu OpenAI API key
```

4. **Crear directorios necesarios**
```bash
mkdir -p data/files
```

5. **Ejecutar aplicación**
```bash
streamlit run app.py
```

6. **Acceder a la aplicación**
```
http://localhost:8501
```

## 📁 Estructura del Proyecto

```
simple-agent-mvp/
├── app.py                 # Aplicación principal Streamlit
├── agent.py              # Lógica del agente principal
├── tools.py              # Implementación de herramientas
├── cost_tracker.py       # Monitoreo y control de costos
├── database.py           # Operaciones de base de datos
├── config.py             # Configuración del sistema
├── requirements.txt      # Dependencias Python
├── README.md             # Este archivo
├── .env.example          # Plantilla de variables de entorno
├── tests/                # Tests unitarios
├── data/                 # Base de datos SQLite y archivos
│   ├── agent.db         # Base de datos principal
│   ├── files/           # Archivos para lectura
│   └── logs/            # Logs del sistema
└── docker/               # Archivos de deployment
    ├── Dockerfile
    └── docker-compose.yml
```

## 🔧 Configuración

### Variables de Entorno (.env)
```bash
# OpenAI API
OPENAI_API_KEY=your_openai_api_key_here

# Budget Control
DAILY_BUDGET=50.0                    # Presupuesto diario en USD
MAX_TOKENS_PER_QUERY=1000           # Máximo tokens por consulta

# Database
DATABASE_PATH=data/agent.db

# File Reading
MAX_FILE_SIZE=1048576               # 1MB en bytes
ALLOWED_DIRECTORY=data/files
```

### Modelos y Costos
```python
# Configurado en config.py
MODELS = {
    "cheap": {
        "name": "gpt-3.5-turbo", 
        "cost_per_1k": 0.0015,      # $0.0015 por 1K tokens
        "max_tokens": 4000
    },
    "balanced": {
        "name": "gpt-4o-mini",
        "cost_per_1k": 0.00015,     # $0.00015 por 1K tokens
        "max_tokens": 8000
    }
}
```

## 🛠️ Herramientas Disponibles

### 1. Web Search Tool
- **Función**: Búsqueda de información actualizada en web
- **API**: DuckDuckGo (gratuita)
- **Uso**: `"Busca información sobre [tema]"`
- **Timeout**: 10 segundos

### 2. File Reading Tool
- **Función**: Lectura y análisis de archivos de texto
- **Formatos**: .txt, .md, .csv, .json
- **Límite**: 1MB por archivo
- **Seguridad**: Acceso restringido a directorio autorizado

### 3. Python Calculator Tool
- **Función**: Cálculos matemáticos seguros
- **Operaciones**: +, -, *, /, (), abs, round, min, max
- **Seguridad**: Lista blanca de operaciones, sin imports

## 💰 Control de Costos

### Características
- **Presupuesto Diario**: Límite configurable ($50 por defecto)
- **Alertas**: 80% y 90% del presupuesto
- **Bloqueo Automático**: Al alcanzar 100% del presupuesto
- **Selección Inteligente**: Modelo apropiado por complejidad de query
- **Tracking en Tiempo Real**: Costo por query visible

### Optimizaciones Implementadas
- **Model Routing**: GPT-3.5 para queries simples, GPT-4o-mini para complejas
- **Prompt Optimization**: Prompts concisos para minimizar tokens
- **Caching**: Prevención de queries duplicadas
- **Budget Controls**: Hard stops y soft warnings

## 📊 Analytics y Monitoreo

### Métricas Disponibles
- **Costo**: Gasto diario, promedio por query, tendencias
- **Uso**: Queries totales, usuarios únicos, herramientas más usadas
- **Performance**: Tiempo de respuesta, tasa de éxito, errores
- **Tools**: Distribución de uso de herramientas

### Dashboard
- Visualización en tiempo real en pestaña "Analytics"
- Métricas de 7 y 30 días
- Gráficos de tendencias y distribuciones

## 🔒 Seguridad

### Medidas Implementadas
- **Input Validation**: Sanitización de todas las entradas
- **File Access Control**: Restricción a directorios autorizados
- **Code Execution Safety**: Lista blanca para calculadora Python
- **API Key Security**: Variables de entorno únicamente
- **Size Limits**: Archivos y queries con límites de tamaño

### Consideraciones
- No autenticación de usuarios (apropiado para MVP interno)
- No encriptación en reposo (SQLite local)
- Sandboxing básico (mejorará en v2.0)

## 🧪 Testing

### Ejecutar Tests
```bash
# Tests unitarios
python -m pytest tests/

# Tests de integración
python -m pytest tests/integration/

# Coverage report
python -m pytest --cov=. tests/
```

### Test Cases Incluidos
- Funcionalidad de herramientas
- Cálculo de costos
- Selección de modelos
- Validación de seguridad

## 🚀 Deployment

### Opción 1: VPS Simple
```bash
# En servidor Ubuntu/CentOS
git clone <repo>
cd simple-agent-mvp
pip install -r requirements.txt
nohup streamlit run app.py --server.port 8501 &
```

### Opción 2: Docker
```bash
# Build image
docker build -t ai-agent-mvp .

# Run container
docker run -d \
  -p 8501:8501 \
  -e OPENAI_API_KEY=your_key \
  -v $(pwd)/data:/app/data \
  ai-agent-mvp
```

### Opción 3: Docker Compose
```bash
# Con nginx proxy
docker-compose up -d
```

## 📈 Roadmap

### v1.1 (Próximas 4 semanas)
- [ ] Mejoras de UX basadas en feedback
- [ ] Optimizaciones de performance
- [ ] Herramientas adicionales según demanda
- [ ] Testing más exhaustivo

### v2.0 (2-3 meses)
- [ ] Autenticación de usuarios
- [ ] Multi-agent coordination
- [ ] Advanced RAG capabilities
- [ ] API REST para integraciones

### v3.0 (6+ meses)
- [ ] Enterprise features
- [ ] Mobile app
- [ ] Advanced analytics
- [ ] Marketplace de herramientas

## 🐛 Troubleshooting

### Problemas Comunes

#### "OpenAI API key not found"
```bash
# Verificar variable de entorno
echo $OPENAI_API_KEY
# Si está vacía, configurar en .env
```

#### "Permission denied" en lectura de archivos
```bash
# Verificar permisos de directorio
chmod 755 data/files
```

#### "Daily budget exceeded"
```bash
# Verificar gasto actual o aumentar presupuesto
# Editar DAILY_BUDGET en .env
```

#### Aplicación no carga
```bash
# Verificar logs
tail -f data/logs/app.log

# Verificar dependencias
pip check
```

## 🤝 Contribuir

### Guidelines
1. Fork el repositorio
2. Crear feature branch (`git checkout -b feature/nueva-herramienta`)
3. Commit cambios (`git commit -m 'Add nueva herramienta'`)
4. Push branch (`git push origin feature/nueva-herramienta`)
5. Crear Pull Request

### Desarrollo Local
```bash
# Setup desarrollo
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate    # Windows
pip install -r requirements-dev.txt
pre-commit install
```

## 📝 Changelog

### v1.0.0 (Actual)
- ✅ Agente conversacional básico
- ✅ 3 herramientas core (web search, file read, calculator)
- ✅ Control de costos en tiempo real
- ✅ Interfaz Streamlit funcional
- ✅ Base de datos SQLite
- ✅ Analytics básicos

## 📄 Licencia

MIT License - Ver `LICENSE` para detalles

## 📞 Soporte

Para preguntas y soporte:
- Crear issue en GitHub
- Email: [tu-email@company.com]
- Documentación: [docs.company.com/ai-agent]

---

**¡Disfruta automatizando tus tareas con tu nuevo agente de IA! 🤖**