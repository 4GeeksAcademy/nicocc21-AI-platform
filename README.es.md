# Brasaland — Sistema de Gestión para Cadena de Restaurantes

[![4Geeks Academy](https://img.shields.io/badge/4Geeks-Academy-blue)](https://4geeksacademy.com)
[![AI Engineering](https://img.shields.io/badge/track-AI%20Engineering-green)](https://4geeksacademy.com/es/programas-de-carrera/ingenieria-ia)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.6-blueviolet)](https://www.typescriptlang.org)
[![Python](https://img.shields.io/badge/Python-3.11-yellow)](https://python.org)
[![Next.js](https://img.shields.io/badge/Next.js-14-purple)](https://nextjs.org)

> **Proyecto transversal del bootcamp de Ingeniería de IA — 4Geeks Academy**  
> Autor: [Nicolás CC21](https://github.com/nicocc21)  
> _English version: [README.md](./README.md)_

---

## 📋 Descripción del Proyecto

**Brasaland** es una cadena de restaurantes de comida a la brasa con **14 locales** en Colombia y Florida. Este proyecto aborda dos grandes problemas del negocio mediante una plataforma tecnológica integral:

1. **📊 Dirección Ejecutiva** — Mariana (CEO) no tiene visibilidad centralizada de costos, ingresos ni rentabilidad por local. Toma decisiones "apagando incendios" sin datos precisos.

2. **🍽️ Operaciones de Restaurante** — El equipo de operaciones no tiene control del inventario en tiempo real, no sabe cuándo reponer stock y no anticipa la demanda según temporadas.

La solución combina **frontends modernos (Next.js)**, una **API central (FastAPI + PostgreSQL)**, pipelines de **telemetría y reporting**, un **agente de IA conversacional** para soporte postventa, un sistema **RAG** de conocimiento, y **workflows agénticos** para automatizar la respuesta a RFPs corporativas.

---

## 🏗️ Arquitectura General

```
┌──────────────────────────────────────────────────────────┐
│                    UIs (Next.js)                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐   │
│  │  Website  │  │Backoffice│  │ Talent Pipeline      │   │
│  │ (Público) │  │ (Interno)│  │ Tracker              │   │
│  └──────────┘  └──────────┘  └──────────────────────┘   │
└──────────────────────────────────────────────────────────┘
         │ HTTP                        │ WebSocket
         ▼                              ▼
┌──────────────────────────────────────────────────────────┐
│              Backend — FastAPI + WSGI                    │
│  ┌────────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │
│  │ Auth &     │ │Incidencias│ │Suppliers │ │Inventory │  │
│  │ Usuarios   │ │ Postventa │ │(CRUD)    │ │(SQLModel)│  │
│  └────────────┘ └──────────┘ └──────────┘ └──────────┘  │
└──────────────────────────────────────────────────────────┘
         │                          │
         ▼                          ▼
┌──────────────┐     ┌─────────────────────────────┐
│  PostgreSQL  │     │  Agente IA (Support)        │
│  (Supabase)  │     │  + MCP Server + Guardrails  │
└──────────────┘     └─────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────┐
│  Servicios Internos                                      │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────────┐  │
│  │  Telemetría  │ │  Reporting   │ │  Workflows (RFP) │  │
│  │  (captura +  │ │  (KPI       │ │  (agénticos)     │   │
│  │   análisis)  │ │   diarios)   │ │                  │   │
│  └──────────────┘ └──────────────┘ └──────────────────┘  │
└──────────────────────────────────────────────────────────┘
```

---

## ✨ Funcionalidades Implementadas por Hito

### ✅ Hito 1 — Web
- Sitio corporativo responsive (`uis/website/`)
- Panel interno de gestión (`uis/backoffice/`)
- Formularios de login, registro y recuperación de contraseña

### ✅ Hito 2 — Programación (TypeScript)
- **Modelo de datos** completo para finanzas e inventario (`src/hito2/types.ts`)
- **Colecciones:** `filtrar()`, `ordenar()`, `buscar()`, `agruparPor()`
- **Reportes agregados:** financiero por local, inventario por insumo
- **Alertas de inventario** que cruzan stock, demanda y consumo
- **Validaciones de negocio** por entidad

### ✅ Hito 3 — UI con IA
- Interfaces generadas con asistencia de IA
- Demo ejecutable: `npm run demo`

### ✅ Hito 4 — Next.js
- **Website público** — Página corporativa con locales
- **Backoffice** — Panel de administración con dashboards
- **Talent Pipeline Tracker** — Seguimiento de reclutamiento

### ✅ Hito 5 — Backend (FastAPI + PostgreSQL)
- API REST con autenticación JWT (`services/brasaland_api/`)
- Módulos: usuarios, perfiles, proveedores, incidencias, inventario
- PostgreSQL con SQLModel (inventario) · TinyDB (módulos legacy)
- Endpoints documentados (ver `api-docs.json`)

### ✅ Hito 6 — Telemetría
- Captura de eventos frontend con buffer, batching y backoff
- Pipeline de KPIs diarios (`services/telemetry/`)
- Exportación nocturna (`scripts/nightly_export.py`)
- Reportes con dataset simulado de 100 incidencias

### ✅ Hito 7 — RAG & Memoria
- Base de conocimiento semántico sobre Brasaland (`docs/rag/`)
- Memoria episódica para el agente de soporte
- Búsqueda contextual en documentación

### ✅ Hito 8 — Agentes
- **Support Agent** conversacional para atención postventa (`agents/support_agent/`)
- Consume el **MCP Server** de Brasaland para datos operativos
- **Guardrails multicapa:** SecurityGuardrail (anti-jailbreak), DomainClassifier, ContentGuardrail
- **Memoria episódica:** recuerda interacciones previa aprobación del usuario
- **Human-in-the-loop:** confirmación humana para acciones críticas

### 🔄 Hito 9 — Workflows Agénticos (RFP)
- Flujo automatizado de RFPs corporativas que reemplaza coordinación manual
- Clasificador/orquestador que decide qué departamentos aplicar
- Estados del ticket: `analizando` → `analisis_completo` → `generando_borrador` → `en_evaluación` → `esperando_aprobación` → `terminado`
- Departamentos: Marketing, Operaciones, Procurement, Training
- Persistencia en PostgreSQL vía SQLModel

### ⏳ Hito 10 — Tiempo Real
- Notificaciones vía SSE (`test_sse_notifications.py`)
- Chat WebSocket (`test_chat_websocket.py`)
- Dashboards en vivo (pendiente de completar)

---

## 🛠️ Stack Tecnológico

| Capa            | Tecnología                                                   |
| --------------- | ------------------------------------------------------------ |
| **Backend**     | Python 3.11+ · FastAPI · Uvicorn · SQLModel · Pydantic       |
| **Frontend**    | Next.js 14 · TypeScript 5.6 · React · Tailwind CSS           |
| **Base de Datos** | PostgreSQL 16 (inventario) · TinyDB (auth/suppliers legacy)|
| **Agentes**     | MCP (Model Context Protocol) · OpenClaw · GPT-4              |
| **Telemetría**  | Prefect · scikit-learn · XGBoost · Matplotlib · Pandas       |
| **DevOps**      | Docker Compose · Nginx/Caddy (proxy inverso)                 |
| **Testing**     | Jest · pytest · GitHub Actions (CI)                          |

---

## 📁 Estructura del Proyecto

```
├── README.md                  ← Versión en inglés
├── README.es.md               ← Este archivo
├── CONTEXT.md                 # Contexto del negocio Brasaland
├── briefing.md                # Briefing del Hito 9 (Workflows)
├── company-choice.md          # Justificación de la selección de empresa
├── docker-compose.yml         # Orquestación de servicios (PostgreSQL + Backend)
├── package.json               # Dependencias TypeScript/Node.js
├── pyproject.toml             # Dependencias Python
├── tsconfig.json              # Configuración TypeScript
├── jest.config.ts             # Configuración de tests
├── api-docs.json              # Documentación de la API
│
├── agents/                    # Agentes de IA
│   └── support_agent/         #   Agente de soporte postventa (Hito 8)
│
├── data/                      # Datos: raw, procesados, pipelines, eval
│
├── docs/                      # Documentación del proyecto
│   ├── ARCHITECTURE_PROPOSAL.md #   Propuesta de arquitectura
│   ├── AUDIT.md / REPORT.md   #   Auditorías de rendimiento frontend
│   ├── PLAN_DOCKERIZACION.md  #   Plan de dockerización
│   ├── PLAN_HITO5_INVENTARIO.md #   Plan del módulo de inventario
│   ├── TELEMETRY_REPORT_PROJECT.md # Reporte de telemetría
│   ├── rag/                   #   Documentación RAG
│   ├── security/              #   Documentación de seguridad
│   └── telemetry/             #   Reportes de telemetría
│
├── infra/                     # Infraestructura y hardening
│
├── mcps/                      # MCP Servers (Model Context Protocol)
│   └── brasaland_mcp/         #   Servidor MCP de Brasaland
│
├── packages/                  # Paquetes compartidos
│   └── shared/                #   @repo/shared-types
│
├── scripts/                   # Scripts de utilidad
│   ├── analyze.py             #   Análisis de incidencias
│   ├── nightly_export.py      #   Exportación nocturna
│   ├── seed_incidents.py      #   Poblado de datos de prueba
│   ├── train_sales_forecast.py #   Modelo predictivo de ventas
│   └── ...
│
├── services/                  # APIs y workers
│   ├── brasaland_api/         #   API principal (FastAPI + WSGI)
│   ├── reporting/             #   Servicio de reportes y KPIs
│   └── telemetry/             #   Pipeline de telemetría
│
├── src/                       # Código TypeScript
│   ├── hito2/                 #   Lógica de negocio (finanzas + inventario)
│   └── auth/                  #   Lógica de autenticación
│
├── tests/                     # Tests automatizados
│   ├── test_login.py
│   ├── test_inventory.py
│   ├── test_incidents.py
│   ├── test_telemetry.py
│   └── ...
│
└── uis/                       # Interfaces de usuario
    ├── website/               #   Sitio web público (Next.js)
    ├── backoffice/            #   Panel de gestión interna (Next.js)
    ├── talent-pipeline-tracker/ #   Tracker de reclutamiento (Next.js)
    └── application/           #   Aplicación (legacy)
```

---

## 🚀 Cómo Empezar

### Prerrequisitos
- Python 3.11+
- Node.js 18+
- Docker y Docker Compose
- PostgreSQL 16 (o usar el contenedor Docker)

### 1. Clonar e instalar dependencias

```bash
git clone https://github.com/nicocc21/nicocc21-seleccion-de-empresa.git
cd nicocc21-seleccion-de-empresa

# Dependencias Python
pip install -e .    # o: pip install -r services/brasaland_api/requirements.txt

# Dependencias Node.js
npm install
```

### 2. Configurar variables de entorno

```bash
cp env/application.example .env
# Editar .env según tu configuración local
```

### 3. Levantar servicios con Docker

```bash
docker compose up --build
```

Esto inicia:
- **PostgreSQL 16** en `localhost:5432`
- **Backend FastAPI** en `localhost:8001`
- **Backend WSGI** en `localhost:8000`

### 4. Inicializar base de datos

```bash
python services/brasaland_api/seed.py           # Datos base
python services/brasaland_api/inventory_seed.py # Datos de inventario
```

### 5. Ejecutar tests

```bash
# TypeScript
npm test

# Python
pytest
```

---

## 📊 Frontends (UIs)

Cada frontend Next.js puede ejecutarse independientemente:

```bash
# Sitio web público (portada corporativa)
cd uis/website && npm run dev          # → http://localhost:3000

# Backoffice (gestión interna)
cd uis/backoffice && npm run dev       # → http://localhost:3001

# Talent Pipeline Tracker
cd uis/talent-pipeline-tracker && npm run dev  # → http://localhost:3002
```

---

## 📈 Demo Rápida

```bash
npm run demo
```

Ejecuta una demostración interactiva de las capacidades del Hito 2:
cálculos financieros por local, alertas de inventario y proyecciones
de demanda según fechas especiales.

---

## 🧪 Tests

```bash
# Tests TypeScript (Jest)
npm test
npm run test:coverage

# Tests Python (pytest)
pytest -v
pytest tests/ -k "inventory"  # Tests específicos de inventario
```

---

## 🔐 Seguridad

- JWT con `python-jose` para autenticación
- Passwords hasheados con `bcrypt`
- PostgreSQL solo accesible desde la red interna de Docker
- Backend solo desde `localhost` (proxy inverso en producción)
- **Guardrails en el agente:** detección de jailbreak, clasificación de dominio, anti-fuga de datos

---

## 📚 Documentación Adicional

| Documento | Descripción |
| --------- | ----------- |
| [`CONTEXT.md`](./CONTEXT.md) | Contexto completo del negocio Brasaland |
| [`briefing.md`](./briefing.md) | Briefing del Hito 9 — Workflows Agénticos |
| [`company-choice.md`](./company-choice.md) | Por qué se eligió Brasaland |
| [`docs/ARCHITECTURE_PROPOSAL.md`](./docs/ARCHITECTURE_PROPOSAL.md) | Propuesta de arquitectura del backend |
| [`docs/AUDIT.md`](./docs/AUDIT.md) | Auditoría de rendimiento frontend |
| [`docs/REPORT.md`](./docs/REPORT.md) | Informe de correcciones aplicadas |
| [`docs/TELEMETRY_REPORT_PROJECT.md`](./docs/TELEMETRY_REPORT_PROJECT.md) | Reporte del sistema de telemetría |
| [`api-docs.json`](./api-docs.json) | Documentación de la API REST |

---

## 🤝 Contribución

Este proyecto es parte del portafolio del bootcamp de **Ingeniería de IA en 4Geeks Academy**.  
Si tienes sugerencias o encuentras errores, abre un issue o un pull request.

---

## 📜 Licencia

MIT © Nicolás CC21 — Proyecto educativo.

---

<p align="center">
  <sub>Hecho con ❤️ y mucha ⚡ durante el bootcamp de Ingeniería de IA · 4Geeks Academy</sub>
</p>

## Contribuidores

Esta plantilla fue creada como parte del Programa de Carrera de Ingeniería de IA de 4Geeks Academy por [@marcogonzalo](https://www.linkedin.com/in/marcogonzalo) y [@alezanchezr](https://x.com/alesanchezr), junto a otros muchos colaboradores. Descubre más sobre nuestro [Curso de Ingeniería de IA](https://4geeksacademy.com/es/programas-de-carrera/ingenieria-ia) y sobre [otros cursos](https://4geeksacademy.com/es/comparar-programas).

Puedes encontrar otras plantillas y recursos similares en la [página de GitHub de 4Geeks Academy](https://github.com/4geeksacademy).

_Esta plantilla la mantiene 4Geeks Academy para el track de Ingeniería de IA. Uso exclusivo del programa._
