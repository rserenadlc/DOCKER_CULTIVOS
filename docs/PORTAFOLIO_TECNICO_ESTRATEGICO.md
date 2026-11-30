Portfolio Técnico-Estratégico: Sistema Inteligente de Recomendación Agroclimática (DOCKER_CULTIVOS)
Autor: Ricardo Serena

Rol: AI Engineer & MLOps Lead

Repositorio Oficial: [https://github.com/rserenadlc/DOCKER_CULTIVOS](https://github.com/rserenadlc/DOCKER_CULTIVOS)

Stack Principal: Python 3.11 | FastAPI | Streamlit | Scikit-Learn / ONNX | MLflow 3.x | Docker | GitHub Actions | GitOps

1. Resumen Ejecutivo y Problema de Negocio
Contexto y Problemática
En el sector agrícola mexicano, la selección empírica de cultivos sin respaldo de análisis edafológico y climático genera pérdidas significativas por bajo rendimiento, uso ineficiente de fertilizantes nitrogenados/fosfatados y vulnerabilidad ante variaciones de precipitación y temperatura. Por otro lado, las herramientas agronómicas tradicionales exigen que el productor cuente con análisis de laboratorio complejos antes de recibir una orientación inicial, creando una barrera de adopción tecnológica.

Propuesta de Valor de la Solución
DOCKER_CULTIVOS es una plataforma de inteligencia artificial lista para producción que democratiza la recomendación agrícola de precisión. A partir de una consulta geográfica intuitiva por ciudad (o parámetros de suelo y clima: Nitrógeno, Fósforo, Temperatura, Humedad, pH y Precipitación), el sistema infiere en milisegundos el cultivo óptimo con mayor probabilidad de éxito agronómico, respaldado por una arquitectura automatizada de grado industrial (MLOps + GitOps).

2. Impacto Estratégico y Valor de Negocio

```mermaid
flowchart LR
    subgraph Tec ["Palancas Tecnológicas (MLOps / GitOps)"]
        T1["Pipeline CI/CT/CD + GitOps"]
        T2["Arquitectura Serverless Bajo Demanda"]
        T3["Healthchecks + Playbook RB-01"]
        T4["MLflow Quality Gate + SHA-256 + skops"]
        T5["FastAPI + Inferencia Optimizada"]
    end

    subgraph Neg ["Impacto Estratégico y Valor de Negocio"]
        N1["Time-to-Market: < 4 min<br/>(vs. días en despliegue manual)"]
        N2["Eficiencia FinOps: -45% a -60%<br/>en costo de cómputo cloud"]
        N3["Continuidad: 99.5% Disponibilidad<br/>y MTTR < 60 segundos"]
        N4["Gobernanza: 0% despliegues<br/>no auditados o degradados"]
        N5["Adopción UX: Latencia < 15 ms<br/>(13x mejor que SLO de 200 ms)"]
    end

    T1 --> N1
    T2 --> N2
    T3 --> N3
    T4 --> N4
    T5 --> N5
```
3. Arquitectura Tecnológica y Decisiones de Diseño
La solución se diseñó bajo el principio de separación de responsabilidades y reproducibilidad total:
  
   - Microservicios Contenerizados (scr/Dockerfile y frontend/Dockerfile): El motor de inferencia (FastAPI) opera de forma independiente a la interfaz de usuario (Streamlit), permitiendo escalar el backend de cómputo sin afectar la capa visual y exponiendo una API REST reutilizable por aplicaciones móviles o sistemas externos.
   - Integración Continua y Pruebas Automatizadas (tests/test_pipeline.py): Implementación de Shift-Left Testing mediante pytest. Antes de entrenar o construir contenedores, el pipeline valida automáticamente el esquema del dataset, la ausencia de valores nulos, los rangos físicos agronómicos ($0 \le \text{pH} \le 14$, $0 \le \text{Humedad} \le 100\%$) y el cumplimiento del contrato de latencia ($< 200\text{ ms}$).
   - Entrenamiento Continuo y Registro Auditable (mlops/train_and_register.py): Uso de MLflow 3.x sobre almacenamiento transaccional SQLite (sqlite:///mlflow.db). Cada corrida calcula la huella criptográfica SHA-256 del dataset de entrenamiento, evalúa Accuracy y F1-Score ponderado, y aplica un Quality Gate estricto que impide exportar el manifiesto productivo si el modelo no supera el umbral establecido.
   - Despliegue Continuo Declarativo (gitops/): En lugar de scripts imperativos frágiles, el pipeline actualiza declarativamente el archivo gitops/docker-compose.gitops.yml con la etiqueta inmutable del commit (SHORT_SHA) y deja trazabilidad firmada mediante el bot de integración (github-actions[bot]).

```mermaid
flowchart TD
    A[👨‍💻 Push a rama main] --> B[1. CI: Pytest<br/>Esquema CSV & Latencia < 200ms]
    B --> C[2. CT: MLflow 3.x + SQLite<br/>Entrenamiento & Quality Gate >= 0.90]
    C --> D[3. CD: Docker Build<br/>Tags inmutables SHA corto]
    D --> E[4. GitOps Sync<br/>Commit automático en gitops/]
    
    subgraph Producción ["Entorno Productivo Reconciliado"]
        F[Streamlit Frontend :8501] -->|API_URL| G[FastAPI Backend :8000]
        G -->|Logs JSON| H[Monitor Drift PSI / KS]
        H -->|PSI >= 0.25| I[Playbook RB-02: Retrain]
        H -->|Error 5xx / SLO| J[Playbook RB-01: Rollback]
    end
    
    E -.->|Despliegue Declarativo| Producción
```

4. Resultados Técnicos Alcanzados

- Desempeño del Modelo Predictivo: Clasificador RandomForestClassifier entrenado con validación estratificada (80/20), superando holgadamente el Quality Gate productivo ($\text{Accuracy} > 95\%$, $\text{F1-Score ponderado} > 0.95$).
- Automatización End-to-End Verificada: Ejecución exitosa del flujo completo de 3 etapas (1. CI - Validación de Datos y Pruebas Unitarias $\rightarrow$ 2. CT - Versionado MLflow y Quality Gate $\rightarrow$ 3. CD & GitOps - Build Docker y Sincronización Declarativa) en 3m 15s totales.
- Observabilidad y Resiliencia Operativa: Implementación de detección estadística de deriva de datos (Data Drift) mediante PSI y prueba de Kolmogorov-Smirnov (KS) sobre variables climáticas críticas, acoplada a los protocolos de autoremediación RB-01 (rollback inmediato) y RB-02 (reentrenamiento controlado).

```mermaid
pie title Distribución del Costo Operativo Mensual (Optimización FinOps)
    "Ahorro logrado (Serverless / Fargate bajo demanda)" : 55
    "Cómputo activo Backend FastAPI" : 30
    "Frontend Streamlit & Observabilidad" : 15
```

```mermaid
xychart-beta
    title "Latencia de Inferencia vs. Umbral SLO (ms)"
    x-axis ["Umbral Máximo SLO", "Modelo Base Python", "Modelo Optimizado Producción"]
    y-axis "Milisegundos (ms)" 0 --> 220
    bar [200, 48, 14]
```
