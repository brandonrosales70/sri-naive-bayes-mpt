# Control de versiones con Git y GitHub

Convenciones del proyecto (Seminario de Investigación 2):

- Rama `main`: solo código probado. Cada experimento va en una rama `experimento/<tema>` y se integra con *merge*.
- Mensajes de commit con prefijos semánticos (Conventional Commits): `feat:`, `fix:`, `docs:`, `test:`, `refactor:`,
  `chore:`, `build:`. El mensaje explica el porqué del cambio.
- Nunca se suben: `.venv/`, `.env`, el registro institucional (`*.xlsx`, `*.csv`), la base `*.db`, los modelos
  `*.joblib` ni las evidencias generadas (ver `.gitignore`).
- Versiones exactas en `requirements.txt`: el entorno se reconstruye con `pip install -r requirements.txt`.

Comandos de referencia:

```bat
git status
git add .
git commit -m "feat: agrega predicción del nivel de riesgo con Naive Bayes categórico"
git checkout -b experimento/umbral-alerta
git checkout main
git merge experimento/umbral-alerta -m "merge: integra ajuste del umbral de alerta"
git branch -d experimento/umbral-alerta
git log --oneline --graph
```
